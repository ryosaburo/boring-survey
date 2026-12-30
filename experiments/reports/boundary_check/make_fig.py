"""福岡市の柱状図の孔と、区の境界（data/derived/base_fukuoka.geojson）の重ね合わせ。
図の主張: 境界は簡略化した線で、境界の近くの孔が「市の外」と判定される。数えるもの: 孔（点）と境界からの距離（km）。
出力: boundary_map.png, boundary_check.json
"""
import csv, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.geometry import shape, Point
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
from matplotlib import font_manager
font_manager.fontManager.addfont("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
plt.rcParams["font.family"] = "Noto Sans CJK JP"

G = json.loads((ROOT / "data/derived/base_fukuoka.geojson").read_text(encoding="utf-8"))
feats = [(f["properties"]["name"], f["properties"]["city"], shape(f["geometry"])) for f in G["features"]]
city = unary_union([g for _, c, g in feats if c])
n_vert = sum(len(p.exterior.coords) for p in getattr(city, "geoms", [city]))

rows = [r for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8-sig")) if r["src"] == "city" and r["lat"]]
pts = []
for r in rows:
    p = Point(float(r["lon"]), float(r["lat"]))
    inside = city.contains(p)
    d = 0.0 if inside else city.distance(p) * 100  # 度→km の目安（1 度 ≒ 100 km）
    owner = next((n for n, c, g in feats if not c and g.contains(p)), "海・範囲外")
    pts.append({"site": r["site"], "lon": p.x, "lat": p.y, "inside": inside, "dist_km": round(d, 2),
                "owner": None if inside else owner, "use": int(r["use"])})
out = [p for p in pts if not p["inside"]]
cat = lambda p: "near" if p["dist_km"] <= 0.5 else ("mid" if p["dist_km"] <= 5 else "far")
summ = {"市の外周の頂点": n_vert, "位置のある福岡市の孔": len(pts), "市の外と判定": len(out),
        "うち境界から0.5km以内": sum(cat(p) == "near" for p in out),
        "うち0.5〜5km": sum(cat(p) == "mid" for p in out), "うち5km超": sum(cat(p) == "far" for p in out),
        "外の孔": out}
(OUT / "boundary_check.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")

COL = {"near": "#e8a33d", "mid": "#c0392b", "far": "#7b2d8b"}
LAB = {"near": "境界から 0.5 km 以内", "mid": "0.5〜5 km", "far": "5 km より遠い（図の外）"}

def draw(ax, box, title, labels=False):
    for name, c, g in feats:
        for poly in getattr(g, "geoms", [g]):
            x, y = poly.exterior.xy
            ax.fill(x, y, color="#dfe9f3" if c else "#f2f2f2", lw=0)
            ax.plot(x, y, color="#2b6cb0" if c else "#aaaaaa", lw=1.2 if c else 0.6)
            if c:
                ax.plot(x, y, "o", color="#2b6cb0", ms=2.2)
        if labels and box[0] < g.centroid.x < box[1] and box[2] < g.centroid.y < box[3]:
            ax.text(g.centroid.x, g.centroid.y, name, fontsize=8, color="#555", ha="center")
    ins = [p for p in pts if p["inside"]]
    ax.scatter([p["lon"] for p in ins], [p["lat"] for p in ins], s=6, color="#4a5568", label="市内と判定")
    for k in ("near", "mid"):
        q = [p for p in out if cat(p) == k]
        ax.scatter([p["lon"] for p in q], [p["lat"] for p in q], s=36, color=COL[k], edgecolor="k", lw=0.5, label=LAB[k], zorder=5)
    ax.set_xlim(box[0], box[1]); ax.set_ylim(box[2], box[3]); ax.set_aspect(1 / 0.834)
    ax.set_title(title, fontsize=10); ax.tick_params(labelsize=7)

fig = plt.figure(figsize=(13, 8.5))
ax = fig.add_axes([0.03, 0.06, 0.58, 0.88])
draw(ax, (130.17, 130.55, 33.47, 33.73), f"福岡市の 7 区（青い線）と柱状図の孔。外周の頂点は {n_vert} 個（青い点）", labels=True)
ax.legend(loc="lower left", fontsize=8)
zooms = [((130.485, 130.505, 33.535, 33.552), "大野城市との境（約 1.9 km 外の孔）"),
         ((130.255, 130.30, 33.575, 33.605), "西区の海沿い"),
         ((130.40, 130.49, 33.64, 33.705), "東区の北（新宮町・久山町との境）")]
for i, (b, t) in enumerate(zooms):
    draw(fig.add_axes([0.66, 0.70 - i * 0.32, 0.32, 0.25]), b, t, labels=True)
far = [p for p in out if cat(p) == "far"]
fig.text(0.03, 0.015, f"5 km より遠い {len(far)} 孔（北緯 34.17 度・東経 130.73 度付近、境界から約 55 km）は図の外。いずれも学習には使っていない。"
         "境界: smartnews-smri/japan-topography（国土数値情報の行政区域を簡略化したもの）", fontsize=8)
fig.savefig(OUT / "boundary_map.png", dpi=130)
print(json.dumps({k: v for k, v in summ.items() if k != "外の孔"}, ensure_ascii=False))
