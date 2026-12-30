"""支持層が浅い地点（本当の深さ 5 m 未満）を、公式のモデル（E38/avg3_xp）がなぜ深く推定したかを地図で見るためのデータ。
dev の交差検証（spatial、5 回）の推定だけを使う。テスト用の地点は使わない。

使い方: uv run python experiments/reports/shallow_map/make_map.py
入力:   data/exp/E38/avg3_xp/preds.csv、data/derived/{terrain_features,seamless_features,fine_terrain}.csv、
        data/derived/base_fukuoka.geojson、data/gsi/tiles/dem5a_png/15（背景の陰影）
出力:   experiments/reports/shallow_map/{relief.png, sites.json, summary.json}
数の定義:
  推定        5 回の推定の平均（m）。どの回もその地点の組を学習に入れていない。
  近い 5 孔    回 0 の学習の組から、同じ工事を除いた、届いた孔の近い順 5 つ（shallow_bias.py と同じ決め方）。
  分け方（浅い地点だけ）
    当たった      推定 < 6 m
    近くも浅い    推定 ≥ 6 m で、近い 5 孔の平均 < 6 m（手がかりはあったのに、モデルが深い方へ戻した）
    近くが深い    推定 ≥ 6 m で、近い 5 孔の平均 ≥ 6 m（近くの孔からは浅いと分からない）
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments/lib"))
sys.path.insert(0, str(ROOT / "experiments/features"))
from common import folds, load  # noqa: E402
from terrain import elev  # noqa: E402

OUT = Path(__file__).parent
D = ROOT / "data/derived"
LF_JA = {"mountain": "山地", "slope": "山地斜面等", "terrace": "台地・段丘", "fan": "扇状地", "floodplain": "氾濫平野",
         "valley": "谷底低地", "natural_levee": "自然堤防", "back_marsh": "後背湿地", "delta": "三角州・海岸低地",
         "beach": "砂州・砂丘", "reclaimed": "埋立地", "fill": "盛土地", "cut": "切土地"}


def rd(path):
    return {r["site"]: r for r in csv.DictReader(path.open(encoding="utf-8"))}


rows = load(target="n50c3")
idx = {r["site"]: i for i, r in enumerate(rows)}
xy = np.array([[r["x"], r["y"]] for r in rows]); z = np.array([r["z"] for r in rows])
reached = np.array([r["reached"] for r in rows]); proj = np.array([r["project"] for r in rows])
TF, SG, FT = rd(D / "terrain_features.csv"), rd(D / "seamless_features.csv"), rd(D / "fine_terrain.csv")
lfcols = [c for c in next(iter(TF.values())) if c.startswith("lf_")]
lith = json.loads((D / "seamless_features_legend.json").read_text(encoding="utf-8"))["岩相（列の番号順）"]

P = {}
for r in csv.DictReader((ROOT / "data/exp/E38/avg3_xp/preds.csv").open(encoding="utf-8")):
    if r["split"] == "spatial" and r["reached"] == "1":
        P.setdefault(r["site"], []).append(float(r["pred"]))
f0 = folds(rows, "spatial", 0)


def geo(s):
    g = SG.get(s)
    if not g:
        return ""
    for i, name in enumerate(lith):
        if g.get(f"sg_lith_{i}") == "1":
            return name.replace("\u3000", " ")
    return "ほか"


def num(d, k):
    try:
        return round(float(d[k]), 1)
    except (KeyError, TypeError, ValueError):
        return None


sites = []
for s, ps in P.items():
    i = idx[s]; r = rows[i]
    if not r["in_city"] or not r["lat"]:
        continue
    tr = np.where((f0 != f0[i]) & reached & (proj != proj[i]))[0]
    dd = cdist(xy[i:i + 1], xy[tr])[0]; o = np.argsort(dd)[:5]
    nb = [{"s": rows[tr[k]]["site"], "z": round(float(z[tr[k]]), 1), "d": round(float(dd[k]) * 1000)} for k in o]
    lf = next((c[3:] for c in lfcols if TF.get(s, {}).get(c) == "1"), "")
    pred = float(np.mean(ps)); nbm = float(np.mean([n["z"] for n in nb]))
    zz = float(z[i])
    if zz >= 5:
        cat = "deep"
    elif pred < 6:
        cat = "hit"
    elif nbm < 6:
        cat = "nbshallow"
    else:
        cat = "nbdeep"
    sites.append({"s": s, "lat": float(r["lat"]), "lon": float(r["lon"]), "z": round(zz, 1), "p": round(pred, 1),
                  "nbm": round(nbm, 1), "nb": nb, "cat": cat, "lf": LF_JA.get(lf, lf), "geo": geo(s),
                  "elev": num(r, "dem_m"), "rel50": num(FT.get(s, {}), "rel_50"),
                  "bmax": num(FT.get(s, {}), "below_max_500"), "name": r["name"]})

# 近い孔の位置（市の外の孔も含む）
need = {n["s"] for x in sites for n in x["nb"]} - {x["s"] for x in sites}
extra = [{"s": s, "lat": float(rows[idx[s]]["lat"]), "lon": float(rows[idx[s]]["lon"]), "z": round(float(z[idx[s]]), 1)}
         for s in need if rows[idx[s]]["lat"]]

# 背景：陰影と標高の色（5 m 標高を約 30 m 間隔で引く）
la = np.array([x["lat"] for x in sites]); lo = np.array([x["lon"] for x in sites])
lat0, lat1 = la.min() - 0.015, la.max() + 0.015
lon0, lon1 = lo.min() - 0.02, lo.max() + 0.02
H, W = int((lat1 - lat0) * 110950 / 30), int((lon1 - lon0) * 111320 * np.cos(np.radians(33.6)) / 30)
LA, LO = np.meshgrid(np.linspace(lat1, lat0, H), np.linspace(lon0, lon1, W), indexing="ij")
E = elev(LA.ravel(), LO.ravel()).reshape(H, W)
sea = ~np.isfinite(E) | (E < -50)
Ef = np.where(sea, 0, E)
gy, gx = np.gradient(Ef, 30, 30)
slope = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy)
az, alt = np.radians(315), np.radians(45)
hs = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - asp), 0, 1)
cm = matplotlib.colors.LinearSegmentedColormap.from_list("t", ["#eef3e6", "#d9e4c4", "#c9b98f", "#a8876a", "#8a7461"])
rgb = cm(np.clip(Ef / 250, 0, 1))[..., :3]
img = rgb * (0.55 + 0.45 * hs[..., None])
img[sea] = [0.84, 0.89, 0.93]
plt.imsave(OUT / "relief.png", img)

city = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
rings = []
for ft in city["features"]:
    g = ft["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    for poly in polys:
        for ring in poly:
            rings.append([[round(a, 5), round(b, 5)] for a, b in ring])

cats = {}
for c in ["hit", "nbshallow", "nbdeep"]:
    m = [x for x in sites if x["cat"] == c]
    cats[c] = {"数": len(m), "本当の平均": round(float(np.mean([x["z"] for x in m])), 2),
               "推定の平均": round(float(np.mean([x["p"] for x in m])), 2),
               "近い 5 孔の平均": round(float(np.mean([x["nbm"] for x in m])), 2),
               "近い孔の距離の中央値（m）": int(np.median([x["nb"][0]["d"] for x in m])),
               "地形分類": dict(sorted({k: sum(1 for x in m if x["lf"] == k) for k in {x["lf"] for x in m}}.items(), key=lambda t: -t[1])[:4]),
               "地表の地質": dict(sorted({k: sum(1 for x in m if x["geo"] == k) for k in {x["geo"] for x in m}}.items(), key=lambda t: -t[1])[:4])}
summary = {"福岡市内・dev・届いた地点": len(sites), "5 m 未満": sum(1 for x in sites if x["z"] < 5), "分け方": cats}
json.dump({"bbox": [lat0, lat1, lon0, lon1], "sites": sites, "extra": extra, "city": rings, "summary": summary},
          (OUT / "sites.json").open("w", encoding="utf-8"), ensure_ascii=False)
(OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=1), H, W, f"nan={sea.mean():.2f}")
