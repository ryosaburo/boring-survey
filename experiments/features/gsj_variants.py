"""産総研の層の特徴の作り方を変えた版を作る（E16）。元の作り方は gsj_strata_features.py（R = 20 m）。

使い方: uv run python experiments/features/gsj_variants.py
出力:   data/derived/gsj_features_r20_dem.csv    地点の標高に孔口標高の代わりに 5 m 標高を使う（地図の格子と同じ作り方）
        data/derived/gsj_features_r20_hdepk4.csv・hdepk16.csv・hdepp1.csv  hdep の近い孔の数（4・16）と重み（距離の 1 乗の逆数）を変えた版（E23）
        data/derived/gsj_features_r20_hdep.csv   産総研の孔ごとに「孔口からの層の深さ」（孔口標高 − 層の底の標高）を出し、
                                                 それを近い 8 孔の距離の 2 乗の逆数で重み付けして平均する（地点の標高を使わない）。
                                                 列の名前は gsh_<面>_depth。d1・cens・n500 は元と同じなので出さない
どちらも、地点から 20 m 以内の産総研の孔は使わない（元と同じ）。
"""
import csv
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D, KX, KY, LAT0, LON0, ROOT  # noqa: E402
from gsj_strata_features import K, SURF, features, surfaces  # noqa: E402

R = 0.02


def write(name, rows):
    with (D / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(name, len(rows))


def hdep_rows(G, gxy, sxy, k=K, power=2):
    """地点（sxy: km）ごとに、近い k 孔（既定 8）（20 m 以内は除く）の「孔口からの層の深さ」の距離の 2 乗の逆数の重み付き平均。"""
    top = np.array([float(g["elev_top"]) for g in G])
    V = surfaces(G)
    tree = cKDTree(gxy)
    dd, ii = tree.query(sxy, k=200)
    out = []
    for s in range(len(sxy)):
        ok = dd[s] > R
        d, i = dd[s][ok], ii[s][ok]
        row = {}
        for key, _ in SURF:
            v, c = V[key]
            sel = (c[i] == 0) & ~np.isnan(v[i])
            d0, i0 = d[sel][:k], i[sel][:k]
            if len(i0):
                w = 1 / np.maximum(d0, 0.01) ** power
                row[f"gsh_{key}_depth"] = round(float((w * (top[i0] - v[i0])).sum() / w.sum()), 3)
            else:
                row[f"gsh_{key}_depth"] = ""
        out.append(row)
    return out


def main():
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    gxy = np.array([[(float(g["lon"]) - LON0) * KX, (float(g["lat"]) - LAT0) * KY] for g in G])
    sxy = np.array([[(float(r["lon"]) - LON0) * KX, (float(r["lat"]) - LAT0) * KY] for r in S])
    dem = np.array([float(r["dem_m"]) if r["dem_m"] != "" else (float(r["elev_m"]) if r["elev_m"] != "" else np.nan) for r in S])
    rows, _ = features(G, gxy, sxy, dem, R)
    write("gsj_features_r20_dem.csv", [{"site": s["site"], **r} for r, s in zip(rows, S)])

    out = [{"site": S[s]["site"], **r} for s, r in enumerate(hdep_rows(G, gxy, sxy))]
    write("gsj_features_r20_hdep.csv", out)
    # E23：近い孔の数と重みの強さを変えた版（列の名前は同じ）
    for name, k, pw in (("hdepk4", 4, 2), ("hdepk16", 16, 2), ("hdepp1", 8, 1)):
        write(f"gsj_features_r20_{name}.csv", [{"site": S[s]["site"], **r} for s, r in enumerate(hdep_rows(G, gxy, sxy, k, pw))])


if __name__ == "__main__":
    main()
