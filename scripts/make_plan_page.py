"""AI 開発の計画（docs/ai_plan.md）を、調査地点の地図と一緒に 1 枚の HTML にする。

使い方: python3 scripts/make_plan_page.py   （先に scripts/plan_stats.py）
出力:   data/artifacts/ai_plan/index.html

図の主張: 調査地点から 500 m 以内に入るのは福岡市の面積の一部で、残りの土地は推定で埋める必要がある。
図が数えるもの: 点 = 調査地点 1 か所。薄い円 = 各地点から半径 500 m（覆う割合は plan_stats.py が 100 m 格子で数えた値）。
"""
import csv
import json
import math
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
KX = 111.32 * math.cos(math.radians(33.6))
KY = 110.95


def main():
    st = json.loads((ROOT / "data" / "derived" / "plan_stats.json").read_text(encoding="utf-8"))
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    city = [(b["lon"], b["lat"]) for b in json.loads(rel.read_text(encoding="utf-8")) if b["lat"] is not None]
    kx = {p.stem for p in (ROOT / "data" / "kunijiban" / "xml" / "boring").glob("*.xml")}
    kuni = [(float(r["longitude"]), float(r["latitude"]))
            for r in csv.DictReader((ROOT / "data" / "kunijiban" / "borings.csv").open(encoding="utf-8")) if r["id"] in kx]
    G = json.loads((ROOT / "data" / "derived" / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    rings = []
    for f in G["features"]:
        if not f["properties"].get("city"):
            continue
        g = f["geometry"]
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            rings.append(poly[0])
    def area(r):  # km²（靴ひもの公式、平面近似）
        return abs(sum((r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1]) for i in range(len(r)))) / 2 * KX * KY
    big = [r for r in rings if area(r) >= 2]  # 図の範囲は 2 km² 以上の島と本土で決める（小呂島などは範囲の外）
    xs = [x for r in big for x, _ in r]
    ys = [y for r in big for _, y in r]
    x0, y1 = min(xs), max(ys)
    W = (max(xs) - x0) * KX  # km
    H = (y1 - min(ys)) * KY
    P = lambda x, y: (round((x - x0) * KX, 3), round((y1 - y) * KY, 3))
    inside = lambda x, y: min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys)
    path = "".join("M" + "L".join("%s,%s" % P(x, y) for x, y in r) + "Z" for r in big)
    circ = lambda pts: "".join('<circle cx="%s" cy="%s" r="0.5"/>' % P(x, y) for x, y in pts if inside(x, y))
    dots = lambda pts, c: "".join('<circle class="%s" cx="%s" cy="%s" r="0.11"/>' % ((c,) + P(x, y)) for x, y in pts if inside(x, y))
    svg = (f'<svg viewBox="-0.5 -0.5 {W + 1:.2f} {H + 1:.2f}" role="img" aria-label="福岡市の調査地点と半径 500 m の範囲">'
           f'<path class="land" d="{path}"/>'
           f'<g class="reach">{circ(city + kuni)}</g>'
           f'<path class="edge" d="{path}"/>'
           f'{dots(kuni, "k")}{dots(city, "c")}'
           f'<g class="scale"><line x1="{W - 5.5:.2f}" y1="{H - 0.6:.2f}" x2="{W - 0.5:.2f}" y2="{H - 0.6:.2f}"/>'
           f'<text x="{W - 3:.2f}" y="{H - 1:.2f}">5 km</text></g></svg>')
    md = (ROOT / "docs" / "ai_plan.md").read_text(encoding="utf-8")
    body = markdown.markdown(md.split("\n", 2)[2], extensions=["tables"])
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    c500 = st["cover_both"]["500m"] * 100
    html = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    html = (html.replace("{{SVG}}", svg).replace("{{BODY}}", body)
            .replace("{{C500}}", f"{c500:.1f}").replace("{{REST}}", f"{100 - c500:.1f}")
            .replace("{{NC}}", str(len(city))).replace("{{NK}}", str(len(kuni))))
    out = ROOT / "data" / "artifacts" / "ai_plan"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(out / "index.html", len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
