"""実験 3：地点ごとに地形の特徴を作る（国土地理院の地形分類と 5 m 標高から）。

使い方: uv run python experiments/features/terrain.py   （先に experiments/features/fetch_gsi_tiles.py）
入力:   data/derived/sites.csv、data/gsi/tiles/、data/gsi/lfc_codes.json
出力:   data/derived/terrain_features.csv（site と下の列）、data/derived/terrain_features_summary.json

どの特徴も、その地点の位置と地図だけから作る。支持層の深さ（答え）や、ほかの地点の値は使わないので、
交差検証の分け方に関係なく先に作ってよい。

地形分類（自然地形・人工地形）: 地点を含むポリゴンのコードを、対応表（国土地理院）で分類名にし、分類ごとの 0/1 の列にする。
  自然地形は lf_<分類名>、人工地形は lfa_<分類名>。どのポリゴンにも入らない地点は、すべて 0（lf_none / lfa_none を 1）。
  学習用の地点に 10 回以上出ない分類は「lf_other」「lfa_other」にまとめる。
標高（dem5a、z15、約 4.7 m の画素）:
  elev        地点の標高（m）
  mean_r      半径 r m の円の中の標高の平均（r = 100, 500, 1000。25 m 間隔の点で数える）
  rel_r       elev − mean_r（まわりより高いか低いか）
  std_500     半径 500 m の中の標高の標準偏差
  slope       地点の東西・南北 ±10 m の差から求めた傾き（度）
  min_1000    半径 1 km の中の標高の最小値。elev_above_min = elev − min_1000
  nodata_1000 半径 1 km の中で標高が無い点（海・水面）の割合
  dist_nodata 地点から一番近い、標高が無い点までの距離（km）。1 km の中に無ければ 1.0（海や川からの距離の目安）
"""
import csv
import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[2]
T = ROOT / "data" / "gsi" / "tiles"
CODES = json.loads((ROOT / "data" / "gsi" / "lfc_codes.json").read_text(encoding="utf-8"))
KX = 111.32 * math.cos(math.radians(33.6))
KY = 110.95


def tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


@lru_cache(maxsize=None)
def lf_tile(layer, x, y):
    p = T / layer / "14" / str(x) / f"{y}.geojson"
    if not p.exists() or p.stat().st_size == 0:
        return None
    feats = json.loads(p.read_text(encoding="utf-8"))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    return STRtree(geoms), geoms, [str(f["properties"].get("code")) for f in feats]


def landform(layer, lat, lon):
    x, y = tile_xy(lat, lon, 14)
    t = lf_tile(layer, int(x), int(y))
    if t is None:
        return "none"
    tree, geoms, codes = t
    pt = Point(lon, lat)
    for i in tree.query(pt):
        if geoms[i].contains(pt):
            return CODES.get(codes[i], "code_" + codes[i])
    return "none"


@lru_cache(maxsize=None)
def dem_tile(x, y):
    p = T / "dem5a_png" / "15" / str(x) / f"{y}.png"
    if not p.exists() or p.stat().st_size == 0:
        return None
    a = np.asarray(Image.open(p).convert("RGB")).astype(np.int64)
    v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    h = np.where(v < 2 ** 23, v * 0.01, (v - 2 ** 24) * 0.01).astype(float)
    h[v == 2 ** 23] = np.nan
    return h


def elev(lats, lons):
    """地点ごとの標高（dem5a、z15 の画素の値）。タイルごとにまとめて引く。"""
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    out = np.full(len(lats), np.nan)
    n = 2 ** 15
    x = (lons + 180) / 360 * n
    y = (1 - np.log(np.tan(np.radians(lats)) + 1 / np.cos(np.radians(lats))) / math.pi) / 2 * n
    tx, ty = x.astype(np.int64), y.astype(np.int64)
    px, py = np.minimum(255, ((x % 1) * 256).astype(np.int64)), np.minimum(255, ((y % 1) * 256).astype(np.int64))
    key = tx * 1000003 + ty
    for k in np.unique(key):
        m = key == k
        t = dem_tile(int(tx[m][0]), int(ty[m][0]))
        if t is not None:
            out[m] = t[py[m], px[m]]
    return out


def disk(lat, lon, r_km, step_km=0.025):
    g = np.arange(-r_km, r_km + 1e-9, step_km)
    dx, dy = np.meshgrid(g, g)
    m = dx ** 2 + dy ** 2 <= r_km ** 2
    return lat + dy[m] / KY, lon + dx[m] / KX, np.hypot(dx[m], dy[m])


NUM = ["elev", "mean_100", "rel_100", "mean_500", "rel_500", "mean_1000", "rel_1000", "std_500", "slope",
       "min_1000", "elev_above_min", "nodata_1000", "dist_nodata"]


def point_features(lat, lon):
    """1 地点の地形の特徴（数値の列と、地形分類の名前 _lf・_lfa）。地点にも、地図用の格子の点にも使う。"""
    r = {"_lf": landform("experimental_landformclassification1", lat, lon),
         "_lfa": landform("experimental_landformclassification2", lat, lon)}
    e0 = elev([lat], [lon])[0]
    r["elev"] = e0
    la, lo, dd = disk(lat, lon, 1.0)
    h = elev(la, lo)
    for rad in (0.1, 0.5, 1.0):
        m = dd <= rad
        mean = np.nanmean(h[m]) if np.isfinite(h[m]).any() else np.nan
        r[f"mean_{int(rad * 1000)}"] = mean
        r[f"rel_{int(rad * 1000)}"] = e0 - mean
    m5 = dd <= 0.5
    r["std_500"] = np.nanstd(h[m5]) if np.isfinite(h[m5]).any() else np.nan
    ex = elev([lat, lat], [lon + 0.01 / KX, lon - 0.01 / KX])
    ey = elev([lat + 0.01 / KY, lat - 0.01 / KY], [lon, lon])
    r["slope"] = math.degrees(math.atan(math.hypot((ex[0] - ex[1]) / 20, (ey[0] - ey[1]) / 20)))
    r["min_1000"] = np.nanmin(h) if np.isfinite(h).any() else np.nan
    r["elev_above_min"] = e0 - r["min_1000"]
    nd = ~np.isfinite(h)
    r["nodata_1000"] = nd.mean()
    r["dist_nodata"] = float(dd[nd].min()) if nd.any() else 1.0
    return r


def encode(r, keep_lf, keep_lfa):
    """point_features の結果を CSV の 1 行（数値の列＋分類の 0/1 の列）にする。"""
    vals = ["" if not np.isfinite(r[c]) else round(float(r[c]), 4) for c in NUM]
    vals += [int(r["_lf"] == k) for k in keep_lf] + [int(r["_lf"] not in keep_lf)]
    vals += [int(r["_lfa"] == k) for k in keep_lfa] + [int(r["_lfa"] not in keep_lfa)]
    return vals


def main():
    sites = [r for r in csv.DictReader((ROOT / "data" / "derived" / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    rows = [dict(point_features(float(s["lat"]), float(s["lon"])), site=s["site"]) for s in sites]
    use = {s["site"] for s in sites if s["use"] == "1"}
    cnt_lf = Counter(r["_lf"] for r in rows if r["site"] in use)
    cnt_lfa = Counter(r["_lfa"] for r in rows if r["site"] in use)
    keep_lf = sorted(k for k, v in cnt_lf.items() if v >= 10)
    keep_lfa = sorted(k for k, v in cnt_lfa.items() if v >= 10)
    cols = ["site"] + NUM + [f"lf_{k}" for k in keep_lf] + ["lf_other"] + [f"lfa_{k}" for k in keep_lfa] + ["lfa_other"]
    with (ROOT / "data" / "derived" / "terrain_features.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([r["site"]] + encode(r, keep_lf, keep_lfa))
    summ = {"定義": __doc__.strip(), "地点": len(rows), "自然地形の分類（学習用の地点の数）": dict(cnt_lf.most_common()),
            "人工地形の分類（学習用の地点の数）": dict(cnt_lfa.most_common()), "列": cols[1:]}
    (ROOT / "data" / "derived" / "terrain_features_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(rows), "地点")
    print("自然地形", cnt_lf.most_common())
    print("人工地形", cnt_lfa.most_common())


if __name__ == "__main__":
    main()
