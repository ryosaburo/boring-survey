"""区ごとに分ける交差検証（1 つの区をまるごと答え合わせにする）で、主な方法を比べる。

使い方: uv run python scripts/exp_ward.py   （先に scripts/make_terrain_features.py）
出力:   data/derived/exp_ward_results.json

分け方:
  地点の区は、福岡市の区の境界（data/derived/base_fukuoka.geojson）に入るかで決める。区に入らない地点（周りの市町・海の上）
  は区を持たない。同じ工事の孔は、その工事の最初の孔の区にまとめる。区を持たない工事は、いつも学習に使う。
  区 w の回: 学習 = 区 w 以外（区を持たない地点を含む）の支持層に届いた地点。答え合わせ = 区 w の福岡市内の地点。
  繰り返しは無い（分け方が 1 通りに決まるため）。
方法: 全体の中央値、クリギング、LightGBM ＋地形（exp1_baselines.py・exp2_gbm.py と同じ作り方）。
成績: 区ごとの MAE と、7 区を合わせた MAE。答え合わせの地点から一番近い学習の地点までの距離の中央値と、1 km より遠い割合も出す。
"""
import csv
import json

import lightgbm as lgb
import numpy as np
from scipy.spatial.distance import cdist
from shapely.geometry import Point, shape

from exp1_baselines import Kriging, Median
from exp2_gbm import BASE, build, choose
from exp_common import D, ROOT, leak_stats, load


def main():
    rows = load()
    G = json.loads((ROOT / "data" / "derived" / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    wards = [(f["properties"]["name"], shape(f["geometry"])) for f in G["features"] if f["properties"].get("city")]
    for r in rows:
        pt = Point(float(r["lon"]), float(r["lat"]))
        r["ward"] = next((n for n, g in wards if g.contains(pt)), None)
    first = {}
    for r in rows:
        first.setdefault(r["project"], r["ward"])
    names = [n for n, _ in wards]
    f = np.array([names.index(first[r["project"]]) if first[r["project"]] else -1 for r in rows])
    xy = np.array([[r["x"], r["y"]] for r in rows])
    z = np.array([r["z"] for r in rows])
    reached = np.array([r["reached"] for r in rows])
    in_city = np.array([r["in_city"] for r in rows])
    proj = np.array([r["project"] for r in rows])
    tf = {r["site"]: r for r in csv.DictReader((D / "terrain_features.csv").open(encoding="utf-8"))}
    cols = [c for c in next(iter(tf.values())).keys() if c != "site"]
    extra = np.array([[float(tf[r["site"]][c]) if tf[r["site"]][c] != "" else np.nan for c in cols] for r in rows])
    err = {m: {} for m in ("全体の中央値", "クリギング", "LightGBM ＋地形")}
    info, lk = {}, {"n_test": 0, "same_project": 0, "within_50m": 0}
    for w, name in enumerate(names):
        tr = (f != w) & reached
        te = (f == w) & in_city & reached
        if te.sum() == 0:
            continue
        for k, v in leak_stats(rows, f, w, tr).items():
            lk[k] += v
        tri, tei = np.where(tr)[0], np.where(te)[0]
        dmin = cdist(xy[tei], xy[tri]).min(1)
        info[name] = {"答え合わせの数": int(te.sum()), "学習の数": int(tr.sum()),
                      "一番近い学習の地点までの距離の中央値（km）": round(float(np.median(dmin)), 3),
                      "1 km より遠い割合": round(float(np.mean(dmin >= 1)), 3)}
        p = {"全体の中央値": Median().fit(xy[tri], z[tri], proj[tri]).predict(xy[tei])[0],
             "クリギング": Kriging().fit(xy[tri], z[tri], proj[tri]).predict(xy[tei])[0]}
        nl, ne, obj = choose(xy, z, proj, extra, tr)
        Xtr = build(xy, z, proj, extra, tri, tri, True)
        Xte = build(xy, z, proj, extra, tri, tei, False)
        p["LightGBM ＋地形"] = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, **BASE).fit(Xtr, z[tri]).predict(Xte)
        for m, v in p.items():
            err[m][name] = list(np.abs(v - z[tei]))
        print(name, info[name], {m: round(float(np.mean(err[m][name])), 2) for m in err}, flush=True)
    out = {"定義": __doc__.strip(), "リークの数": lk, "区ごと": info,
           "MAE（区ごと）": {m: {n: round(float(np.mean(e)), 3) for n, e in d.items()} for m, d in err.items()},
           "MAE（7 区を合わせて）": {m: round(float(np.mean(sum(d.values(), []))), 3) for m, d in err.items()}}
    (D / "exp_ward_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("リーク", lk)
    print("7 区を合わせた MAE", out["MAE（7 区を合わせて）"])


if __name__ == "__main__":
    main()
