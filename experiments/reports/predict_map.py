"""地図用：今のいちばんの推定（E08/conflog_spatial と同じ作り方）を、全部の地点で学習し、福岡市の 250 m の格子に当てる。

使い方: uv run python experiments/reports/predict_map.py   （先に experiments/features/fetch_gsi_tiles.py --grid）
入力:   data/derived/sites.csv、terrain_features.csv、gsj_features_r20.csv、data/gsj/strata_2013.csv、data/gsi/tiles/
出力:   data/derived/map_grid.csv（格子の点ごとの推定）、experiments/reports/map_grid_summary.json（定義と選んだパラメータ）

学習: 支持層に届いた全地点（福岡市内と周り。標高のずれで外した地点は使わない＝common.load と同じ）。
パラメータと 80% 区間: E08 と同じ（内側の交差検証は 1 km ブロック＋工事で 4 組、残差は log(1 + 深さ) の差で、
  学習の地点までの距離の帯ごとの 10% 点と 90% 点）。experiments/lib/gbm.py の gbm_model をそのまま呼ぶ。
格子の点の特徴:
  近くの地点   学習の全地点から作る（格子の点は工事を持たないので、同じ工事を除く処理は無い）。
  地形         experiments/features/terrain.py の point_features（地点と同じ作り方）。
  産総研の層   experiments/features/gsj_strata_features.py の features（R = 20 m）。孔口標高の代わりに 5 m 標高を使う。
  5 m 標高が無い点（海・池など）は除く。
これは交差検証ではない。格子の推定の誤差の目安は、交差検証の距離の帯ごとの MAE（compare_all_spatial.json）で示す。
"""
import csv
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.spatial.distance import cdist

H = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / "lib"))
sys.path.insert(0, str(H / "features"))
from common import D, ROOT, city_grid, load, wards, xy_of  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
import gsj_strata_features as gsf  # noqa: E402
import terrain  # noqa: E402

FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]


def main():
    rows = load()
    X, cols = load_extra(FILES, rows)
    g = city_grid()
    lat, lon, ward = g[:, 0], g[:, 1], g[:, 2].astype(int)
    # 地形（地点と同じ列の並び）
    tcols = [c for c in next(csv.reader(open(FILES[0], encoding="utf-8")))][1:]
    keep_lf = [c[3:] for c in tcols if c.startswith("lf_") and c != "lf_other"]
    keep_lfa = [c[4:] for c in tcols if c.startswith("lfa_") and c != "lfa_other"]
    T, lf = [], []
    for la, lo in zip(lat, lon):
        r = terrain.point_features(la, lo)
        T.append([np.nan if v == "" else float(v) for v in terrain.encode(r, keep_lf, keep_lfa)])
        lf.append(r["_lf"])
    T = np.array(T)
    elev = T[:, 0]
    ok = np.isfinite(elev)
    # 産総研の層
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    gxy = np.column_stack(xy_of([float(x["lon"]) for x in G], [float(x["lat"]) for x in G]))
    pxy = np.column_stack(xy_of(lon, lat))
    gs, _ = gsf.features(G, gxy, pxy, elev, 0.02)
    gcols = cols[len(tcols):]
    S = np.array([[np.nan if r[c] == "" else float(r[c]) for c in gcols] for r in gs])
    Xg = np.hstack([T, S])[ok]
    pxy, lat, lon, ward, elev = pxy[ok], lat[ok], lon[ok], ward[ok], elev[ok]
    lf = [x for x, k in zip(lf, ok) if k]

    tr = np.array([i for i, r in enumerate(rows) if r["reached"]])
    n = len(rows)
    c = SimpleNamespace(xy=np.vstack([[[r["x"], r["y"]] for r in rows], pxy]),
                        z=np.concatenate([[r["z"] for r in rows], np.full(len(pxy), np.nan)]),
                        proj=np.array([r["project"] for r in rows] + [f"grid_{i}" for i in range(len(pxy))]),
                        elev=None)
    model = gbm_model(np.vstack([X, Xg]), cols, inner="spatial", interval="conformal_log")
    te = np.arange(n, n + len(pxy))
    out = model(c, tr, te)
    dmin = cdist(pxy, c.xy[tr]).min(1)
    city_tr = np.array([i for i in tr if rows[i]["in_city"]])
    dmin_c = cdist(pxy, c.xy[city_tr]).min(1)
    W = [w for w, _ in wards()]
    with (D / "map_grid.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lat", "lon", "ward", "elev", "landform", "pred", "lo", "hi", "dmin_km", "dmin_city_km", "gs_bedrock_d1"])
        bi = gcols.index("gs_bedrock_d1")
        for j in range(len(pxy)):
            lo_, hi_ = sorted((out["lo"][j], out["hi"][j]))
            w.writerow([round(lat[j], 5), round(lon[j], 5), W[ward[j]], round(elev[j], 2), lf[j], round(out["pred"][j], 2),
                        round(lo_, 2), round(hi_, 2), round(dmin[j], 3), round(dmin_c[j], 3),
                        "" if not np.isfinite(S[ok][j, bi]) else round(S[ok][j, bi], 3)])
    summ = {"定義": __doc__.strip(), "格子の点（市内）": int(len(ok)), "5 m 標高がある点（推定した点）": int(ok.sum()),
            "学習の地点（届いた）": int(len(tr)), "選んだパラメータ": list(out["params"]),
            "推定の深さ（m）": {"中央値": round(float(np.median(out["pred"])), 2), "10%": round(float(np.quantile(out["pred"], 0.1)), 2),
                           "90%": round(float(np.quantile(out["pred"], 0.9)), 2)},
            "市内の届いた地点から 1 km より遠い点の割合": round(float((dmin_c > 1).mean()), 3)}
    (H / "reports" / "map_grid_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "定義"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
