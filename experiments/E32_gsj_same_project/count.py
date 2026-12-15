"""E32 の前に：産総研の層の特徴を作る孔のうち、答え合わせの地点と同じ工事の孔がどれだけあるかを数える（モデルは回さない）。

使い方: uv run python experiments/E32_gsj_same_project/count.py
入力:   data/gsj/strata_2013.csv、data/derived/sites.csv、experiments/lib/common.load（dev）
出力:   experiments/E32_gsj_same_project/results/count.json、data/derived/gsj_hole_project.csv（産総研の孔ごとの工事。結べた孔だけ）
結び方: 産総研の孔から 10 m 以内に sites.csv の地点（use に関係なく）があれば同じ孔とみなし、いちばん近い地点の project を付ける。
数えるもの（dev の、福岡市内・支持層に届いた・標高のずれなしの地点）:
  近い 8 孔     地点から 20 m より遠い産総研の孔のうち近い 8 孔（孔ごとの深さの特徴 hdep が使う孔の目安。面ごとの欠けは見ない）で、
                同じ工事の孔の数。1 本でもある地点の割合と、8 孔の中の割合。
  いちばん近い孔  20 m より遠いいちばん近い孔が同じ工事である地点の割合。
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from common import KX, KY, LAT0, LON0, D, load  # noqa: E402

R, K, LINK = 0.02, 8, 0.01


def link():
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    S = [s for s in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if s["lat"]]
    gxy = np.array([[(float(g["lon"]) - LON0) * KX, (float(g["lat"]) - LAT0) * KY] for g in G])
    sxy = np.array([[(float(s["lon"]) - LON0) * KX, (float(s["lat"]) - LAT0) * KY] for s in S])
    d, i = cKDTree(sxy).query(gxy)
    proj = [S[j]["project"] if dd <= LINK else "" for dd, j in zip(d, i)]
    with (D / "gsj_hole_project.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "site", "project", "dist_m"])
        for g, p, dd, j in zip(G, proj, d, i):
            if p:
                w.writerow([g["id"], S[j]["site"], p, round(dd * 1000, 1)])
    return G, gxy, np.array(proj)


def main():
    G, gxy, gproj = link()
    rows = [r for r in load() if r["in_city"] and r["reached"] and not r["flag"]]
    xy = np.array([[r["x"], r["y"]] for r in rows])
    dd, ii = cKDTree(gxy).query(xy, k=60)
    n_any, frac, first = 0, [], 0
    for r, d, i in zip(rows, dd, ii):
        sel = i[d > R][:K]
        same = gproj[sel] == r["project"]
        n_any += bool(same.any())
        frac.append(same.mean())
        first += bool(same[0])
    out = {"定義": __doc__.strip(), "産総研の孔": len(G), "私たちの地点と結べた孔": int((gproj != "").sum()),
           "答え合わせの地点": len(rows),
           "近い 8 孔に同じ工事の孔が 1 本でもある地点": n_any, "その割合": round(n_any / len(rows), 3),
           "近い 8 孔の中の同じ工事の孔の割合（平均）": round(float(np.mean(frac)), 3),
           "いちばん近い孔が同じ工事の地点": first, "その割合（いちばん近い孔）": round(first / len(rows), 3)}
    (ROOT / "experiments" / "E32_gsj_same_project" / "results" / "count.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
