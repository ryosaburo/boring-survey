"""E48：細かい地形の特徴（尾根か谷か、丘のふもとか）。5 m 標高（dem5a）から、地点の位置だけで作る（答えは使わない）。

使い方: uv run python experiments/features/fine_terrain.py
入力:   data/derived/sites.csv（福岡市と周り）、data/gsi/tiles/dem5a_png/15/
出力:   data/derived/fine_terrain.csv
列:
  rel_25, rel_50   地点の標高 − 半径 25・50 m の円の中の標高の平均（5 m 間隔の点）。正なら尾根・高まり、負なら谷・くぼみ
  curv_10, curv_25 東西南北に 10・25 m 離れた 4 点の平均 − 地点の標高（正なら谷の形）
  max_500          半径 500 m の中の標高の最大値。below_max_500 = max_500 − 地点の標高（丘のふもとか）
  frac_high_500    半径 500 m の中で、地点より 10 m 以上高い点の割合
  steep_500        半径 500 m の中で、隣の点（25 m）との傾きが 15 度を超える点の割合（近くに急な斜面＝岩の丘があるか）
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terrain import KX, KY, disk, elev  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data" / "derived"
COLS = ["rel_25", "rel_50", "curv_10", "curv_25", "max_500", "below_max_500", "frac_high_500", "steep_500"]


def fine_features(lat, lon):
    e0 = elev([lat], [lon])[0]
    r = {}
    la, lo, dd = disk(lat, lon, 0.05, 0.005)
    h = elev(la, lo)
    for rad in (0.025, 0.05):
        m = dd <= rad
        r[f"rel_{int(rad * 1000)}"] = e0 - np.nanmean(h[m]) if np.isfinite(h[m]).any() else np.nan
    for dist in (0.01, 0.025):
        dl, dn = dist / KY, dist / KX
        v = elev([lat + dl, lat - dl, lat, lat], [lon, lon, lon + dn, lon - dn])
        r[f"curv_{int(dist * 1000)}"] = np.nanmean(v) - e0 if np.isfinite(v).any() else np.nan
    g = np.arange(-0.5, 0.5 + 1e-9, 0.025)
    gx, gy = np.meshgrid(g, g)
    H = elev((lat + gy / KY).ravel(), (lon + gx / KX).ravel()).reshape(gx.shape)
    inside = np.hypot(gx, gy) <= 0.5
    hv = H[inside]
    ok = np.isfinite(hv)
    r["max_500"] = np.nanmax(hv) if ok.any() else np.nan
    r["below_max_500"] = r["max_500"] - e0
    r["frac_high_500"] = float((hv[ok] > e0 + 10).mean()) if ok.any() else np.nan
    with np.errstate(invalid="ignore"):
        sx = np.abs(np.diff(H, axis=1))[:-1, :] / 25
        sy = np.abs(np.diff(H, axis=0))[:, :-1] / 25
        s = np.degrees(np.arctan(np.hypot(sx, sy)))
    sm = s[inside[:-1, :-1]]
    r["steep_500"] = float((sm[np.isfinite(sm)] > 15).mean()) if np.isfinite(sm).any() else np.nan
    return r


def main():
    rows = list(csv.DictReader((D / "sites.csv").open(encoding="utf-8")))
    with (D / "fine_terrain.csv").open("w", encoding="utf-8", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["site"] + COLS)
        for i, s in enumerate(rows):
            if not s["lat"]:
                w.writerow([s["site"]] + [""] * len(COLS))
                continue
            f = fine_features(float(s["lat"]), float(s["lon"]))
            w.writerow([s["site"]] + [("" if not np.isfinite(f[c]) else round(float(f[c]), 3)) for c in COLS])
            if i % 300 == 0:
                print(i, len(rows), flush=True)
    print(D / "fine_terrain.csv")


if __name__ == "__main__":
    main()
