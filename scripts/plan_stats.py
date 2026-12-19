"""AI 開発の計画（docs/ai_plan.md）に載せる数を数える。

使い方: python3 scripts/plan_stats.py
入力:
  data/artifacts/福岡市地質データ_*/boreholes.json   福岡市の柱状図 446 件（読み取り結果）
  data/kunijiban/borings.csv                         KuniJiban の地点（緯度経度つき）
  data/kunijiban/xml/boring/*.xml                    KuniJiban の柱状図 XML がある地点
  data/derived/base_fukuoka.geojson                  区の境界（city = true の 7 区を福岡市とする）
出力: data/derived/plan_stats.json と標準出力

定義:
  位置あり     lat, lon がある地点（福岡市の柱状図は latlon_source を問わない）
  覆う割合     福岡市の範囲に 100 m 間隔の格子点を置き、いちばん近い地点までの距離が
               250 m / 500 m / 1000 m 以内の格子点の割合（距離は緯度 33.6 度での平面近似）
  支持層の目安 標準貫入試験で N 値 50 以上が初めて出た試験の深度（試験の開始深度）
"""
import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KX = 111.32 * math.cos(math.radians(33.6))  # km / 経度 1 度
KY = 110.95                                   # km / 緯度 1 度


def inside(x, y, ring):
    c = False
    for i in range(len(ring)):
        x1, y1 = ring[i - 1]
        x2, y2 = ring[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def main():
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    B = json.loads(rel.read_text(encoding="utf-8"))
    city = [(b["lon"], b["lat"]) for b in B if b["lat"] is not None]
    K = list(csv.DictReader((ROOT / "data" / "kunijiban" / "borings.csv").open(encoding="utf-8")))
    kx = {p.stem for p in (ROOT / "data" / "kunijiban" / "xml" / "boring").glob("*.xml")}
    kuni = [(float(r["longitude"]), float(r["latitude"])) for r in K if r["id"] in kx]

    G = json.loads((ROOT / "data" / "derived" / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    polys = []
    for f in G["features"]:
        if not f["properties"].get("city"):
            continue
        g = f["geometry"]
        parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        polys += [(f["properties"]["name"], poly[0]) for poly in parts]
    xs = [x for _, r in polys for x, _ in r]
    ys = [y for _, r in polys for _, y in r]
    step = 0.1  # km
    grid = []
    y = min(ys)
    while y <= max(ys):
        x = min(xs)
        while x <= max(xs):
            for name, r in polys:
                if inside(x, y, r):
                    grid.append((x, y, name))
                    break
            x += step / KX
        y += step / KY

    def cover(pts):
        out = {}
        for d in (0.25, 0.5, 1.0):
            n = 0
            for gx, gy, _ in grid:
                if any(((gx - px) * KX) ** 2 + ((gy - py) * KY) ** 2 <= d * d for px, py in pts):
                    n += 1
            out[f"{int(d * 1000)}m"] = round(n / len(grid), 3)
        return out

    n50 = []
    for b in B:
        s = [x for x in b["spt"] if x.get("n_value") is not None and x.get("depth_m") is not None]
        if s:
            h = [x["depth_m"] for x in s if x["n_value"] >= 50]
            n50.append(h[0] if h else None)
    reach = [d for d in n50 if d is not None]
    stats = {
        "city_total": len(B),
        "city_located": len(city),
        "city_latlon_source": dict(Counter(b["latlon_source"] for b in B if b["lat"] is not None)),
        "kuni_points": len(K),
        "kuni_with_xml": len(kuni),
        "grid_points_100m": len(grid),
        "area_km2_approx": round(len(grid) * step * step, 1),
        "cover_city": cover(city),
        "cover_kuni": cover(kuni),
        "cover_both": cover(city + kuni),
        "city_with_spt": len(n50),
        "city_n50_reached": len(reach),
        "city_n50_depth_median": statistics.median(reach),
        "city_n50_depth_quartiles": statistics.quantiles(reach, n=4),
    }
    (ROOT / "data" / "derived" / "plan_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
