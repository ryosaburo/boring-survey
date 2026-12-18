"""アプリ用：共有物に載せているモデル（E38/avg3_xp と同じ作り、支持層 = N 値 50 以上が下 3 m も続く最初の深さ）を、
テストの後に全部の孔で学習し直し、福岡市の 250 m の格子に当てる。学習済みのモデルも保存する。

使い方: uv run python experiments/reports/predict_grid.py
入力:   data/derived/sites.csv・sites_wide.csv・spt_depths*.csv・terrain_features.csv・gsj_features_r20_xp.csv・
        gsj_features_r20_hdep_xp.csv・gsj_features_r20_dem.csv、data/gsj/strata_2013.csv、data/gsi/tiles/
出力:   release/grid.json（アプリが読む格子の推定）、release/models/（学習済みの LightGBM 3 つと列の名前）、
        release/grid_summary.json（数と定義）、data/derived/grid_n50c3.csv（同じ値の CSV）
学習の孔: 支持層に届いた孔すべて。テスト用に取り分けていた孔も入れる（テストは 2026-12-18 に済んだ）。
  広い範囲の KuniJiban は wide.load_wide の規則のまま（テスト用の工事の孔は除かれる）。
モデル: E38/avg3_xp と同じ。gbm2 の LightGBM を学習の孔の組み方を変えて 3 つ（市内と周り / ＋標高のずれのある孔 / ＋広い範囲）作り、
  推定・80% 区間の下限・上限をそれぞれ平均する。パラメータは gbm2 の内側の交差検証で選ぶ。
格子の点の特徴（学習の孔と同じ関数で作る）:
  地形   terrain.point_features と terrain.encode
  地層   gsj_strata_features.features（R = 20 m）と gsj_variants.hdep_rows。孔口標高の代わりに 5 m 標高を使う。
         格子の点は工事を持たないので、同じ工事の産総研の孔を除く処理は無い（学習の孔の値 *_xp とはその点だけ違う）。
  近くの孔 gbm2.Feats（学習の孔すべてから）
  5 m 標高が無い点（海・池など）は除く。
確かめ: 学習の孔 60 か所で、格子の点と同じ関数で作った地形の列と、terrain_features.csv の値が合うかを数える（grid_summary.json）。
これは交差検証ではない。誤差の目安は、テスト用の 138 地点の答え合わせ（experiments/TEST_LOG.md）の値で示す。
"""
import csv
import datetime
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.spatial.distance import cdist

H = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / "lib"))
sys.path.insert(0, str(H / "features"))
import gbm2  # noqa: E402
from common import D, ROOT, city_grid, load, wards, xy_of  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402
import gsj_strata_features as gsf  # noqa: E402
import gsj_variants as gsv  # noqa: E402
import terrain  # noqa: E402

T = "n50c3"
TF = D / "terrain_features.csv"
FILES = [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
FILES_DEM = [TF, D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]
OUT = ROOT / "release"
VERSION = "2026-12-19-gbm3"


def grid_features(lat, lon, tcols, gcols, G, gxy):
    keep_lf = [c[3:] for c in tcols if c.startswith("lf_") and c != "lf_other"]
    keep_lfa = [c[4:] for c in tcols if c.startswith("lfa_") and c != "lfa_other"]
    Tm = []
    for la, lo in zip(lat, lon):
        r = terrain.point_features(la, lo)
        Tm.append([np.nan if v == "" else float(v) for v in terrain.encode(r, keep_lf, keep_lfa)])
    Tm = np.array(Tm)
    elev = Tm[:, 0]
    pxy = np.column_stack(xy_of(np.asarray(lon), np.asarray(lat)))
    gs, _ = gsf.features(G, gxy, pxy, elev, 0.02)
    gh = gsv.hdep_rows(G, gxy, pxy)
    rows = [dict(a, **b) for a, b in zip(gs, gh)]
    S = np.array([[np.nan if r.get(c, "") == "" else float(r[c]) for c in gcols] for r in rows])
    return np.hstack([Tm, S]), pxy, elev


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "models").mkdir(exist_ok=True)
    rows = load(part="all", flag="train", target=T) + load_wide(target=T)
    X, cols = load_extra_wide(FILES, rows)
    Xd, _ = load_extra_wide(FILES_DEM, rows)
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    tcols = next(csv.reader(TF.open(encoding="utf-8")))[1:]
    gcols = cols[len(tcols):]
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    gxy = np.column_stack(xy_of(np.array([float(x["lon"]) for x in G]), np.array([float(x["lat"]) for x in G])))
    summ = {"定義": __doc__.strip(), "モデルの版": VERSION, "作った日": datetime.date.today().isoformat()}

    # 確かめ：学習の孔で、格子と同じ関数の地形の列が CSV と合うか
    rng = np.random.default_rng(0)
    city_i = [i for i, r in enumerate(rows) if r["in_city"] and not r["flag"]]
    pick = rng.choice(city_i, 60, replace=False)
    Xc, _, _ = grid_features([float(rows[i]["lat"]) for i in pick], [float(rows[i]["lon"]) for i in pick], tcols, gcols, G, gxy)
    a, b = Xc[:, :len(tcols)], X[pick, :len(tcols)]
    same = np.isclose(a, b, atol=1e-3, equal_nan=True)
    summ["確かめ：地形の列が CSV と合った割合（学習の孔 60 か所）"] = round(float(same.mean()), 4)
    summ["確かめ：合わなかった列"] = sorted({tcols[j] for j in np.where(~same.all(0))[0]})
    # 地層の列：同じ孔で、孔口標高を使って features・hdep_rows を回し、同じ工事を除かない元の表（gsj_features_r20*.csv）と比べる
    Xo, ocols = load_extra_wide([D / "gsj_features_r20.csv", D / "gsj_features_r20_hdep.csv"], rows)
    sx = np.column_stack(xy_of(np.array([float(rows[i]["lon"]) for i in pick]), np.array([float(rows[i]["lat"]) for i in pick])))
    se = np.array([float(rows[i]["elev_m"]) if rows[i]["elev_m"] != "" else float(rows[i]["dem_m"]) for i in pick])
    g1, _ = gsf.features(G, gxy, sx, se, 0.02)
    g2 = gsv.hdep_rows(G, gxy, sx)
    Sg = np.array([[np.nan if dict(a, **b).get(c_, "") == "" else float(dict(a, **b)[c_]) for c_ in ocols] for a, b in zip(g1, g2)])
    same2 = np.isclose(Sg, Xo[pick], atol=1e-3, equal_nan=True)
    summ["確かめ：地層の列が元の表と合った割合（同じ 60 か所、孔口標高で）"] = round(float(same2.mean()), 4)

    # 格子の点
    g = city_grid()
    lat, lon, ward = g[:, 0], g[:, 1], g[:, 2].astype(int)
    Xg, pxy, elev = grid_features(lat, lon, tcols, gcols, G, gxy)
    ok = np.isfinite(elev)
    Xg, pxy, lat, lon, ward, elev = Xg[ok], pxy[ok], lat[ok], lon[ok], ward[ok], elev[ok]

    n = len(rows)
    c = SimpleNamespace(xy=np.vstack([[[r["x"], r["y"]] for r in rows], pxy]),
                        z=np.concatenate([[r["z"] for r in rows], np.full(len(pxy), np.nan)]),
                        proj=np.array([r["project"] for r in rows] + [f"grid_{i}" for i in range(len(pxy))]),
                        reached=np.concatenate([[r["reached"] for r in rows], np.zeros(len(pxy), bool)]))
    Xall = np.vstack([X, Xg])
    reached = np.array([r["reached"] for r in rows])
    te = np.arange(n, n + len(pxy))
    inner = gbm2.gbm2_model(Xall, cols)
    parts = {"市内と周り": ~is_f & ~is_w, "＋標高のずれのある孔": ~is_w, "＋広い範囲": ~is_f}
    orig_fp, last = gbm2.fit_predict, {}

    def capture(*a, **k):  # 最後に学習したモデル（選んだパラメータで tr 全体）を取っておく
        out, m = orig_fp(*a, **k)
        last["m"] = m
        return out, m
    gbm2.fit_predict = capture
    outs, meta = [], []
    for k, (name, m) in enumerate(parts.items()):
        tr = np.where(m & reached)[0]
        o = inner(c, tr, te)
        outs.append(o)
        fn = f"gbm_{k + 1}.txt"
        last["m"].booster_.save_model(str(OUT / "models" / fn))
        # 確かめ：保存したファイルを読み直して、同じ推定が出るか（目的の値は深さのまま、0 未満は 0）
        import lightgbm as lgb
        Fk = gbm2.Feats(c, Xall, cols, (), {})
        rep = np.maximum(lgb.Booster(model_file=str(OUT / "models" / fn)).predict(Fk.build(tr, te, False)), 0)
        summ.setdefault("確かめ：保存したモデルの推定との差の最大（m）", []).append(round(float(np.abs(rep - o["pred"]).max()), 6))
        meta.append({"ファイル": fn, "学習の孔": name, "孔の数": int(len(tr)), "選んだパラメータ": list(o["params"])})
    gbm2.fit_predict = orig_fp
    pred = np.mean([o["pred"] for o in outs], 0)
    lo = np.mean([np.minimum(o["lo"], o["hi"]) for o in outs], 0)
    hi = np.mean([np.maximum(o["lo"], o["hi"]) for o in outs], 0)
    F = gbm2.Feats(c, Xall, cols, (), {})
    (OUT / "models" / "columns.json").write_text(json.dumps({"列の並び（Feats.names）": F.names, "モデル": meta}, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    tr_all = np.where(reached)[0]
    city_tr = np.array([i for i in tr_all if rows[i]["in_city"]])
    dmin_c = cdist(pxy, c.xy[city_tr]).min(1)
    W = [w for w, _ in wards()]
    recs = [[round(float(lat[j]), 5), round(float(lon[j]), 5), W[ward[j]], round(float(pred[j]), 1), round(float(lo[j]), 1),
             round(float(hi[j]), 1), round(float(dmin_c[j]), 2)] for j in range(len(pxy))]
    with (D / "grid_n50c3.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lat", "lon", "ward", "pred_m", "lo_m", "hi_m", "dmin_km"])
        w.writerows(recs)
    grid = {"model_version": VERSION, "step_km": 0.25,
            "columns": ["lat", "lon", "ward", "pred_m", "lo_m", "hi_m", "dmin_km"],
            "note": "支持層（N 値 50 以上が下 3 m も続く最初の深さ）の推定。pred_m 推定、lo_m・hi_m 80% 区間、dmin_km 一番近い福岡市内の孔までの距離。参考の値で、正式な地盤調査の代わりにはならない。",
            "rows": recs}
    (OUT / "grid.json").write_text(json.dumps(grid, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    summ.update({"学習の孔（届いた）": int(reached.sum()), "うち福岡市内": int(len(city_tr)), "モデル": meta,
                 "格子の点（市内）": int(len(g)), "5 m 標高がある点（推定した点）": int(ok.sum()),
                 "推定の深さ（m）": {q: round(float(np.quantile(pred, v)), 2) for q, v in [("10%", 0.1), ("中央値", 0.5), ("90%", 0.9)]},
                 "80% 区間の幅の中央値（m）": round(float(np.median(hi - lo)), 1),
                 "市内の孔から 1 km より遠い点の割合": round(float((dmin_c > 1).mean()), 3),
                 "grid.json の大きさ（KB）": round((OUT / "grid.json").stat().st_size / 1024, 1)})
    (OUT / "grid_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
