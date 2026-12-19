"""工事ごとに、地理院の標準地図と空中写真に孔を描いた画像を作る（目で確かめるため）。
赤 = 標高のずれで外した孔（数字は 柱状図の孔口標高 − 5 m 標高、m）、青 = 同じ工事の外していない孔。
出力: experiments/E33_flag_check/maps/<番号>.png と maps/index.csv（番号と工事名）。"""
import csv
import math
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "maps"
URL = {"std": "https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png",
       "photo": "https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg"}
FONT = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 15) if Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc").exists() else ImageFont.load_default()


def px(lat, lon, z):
    n = 2 ** z * 256
    return (lon + 180) / 360 * n, (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n


def tile(kind, z, x, y):
    p = ROOT / "data/gsi/tiles" / kind / str(z) / str(x) / f"{y}.img"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            p.write_bytes(urllib.request.urlopen(urllib.request.Request(URL[kind].format(z=z, x=x, y=y), headers={"User-Agent": "boring-survey-downloader"}), timeout=20).read())
        except Exception:
            p.write_bytes(b"")
        time.sleep(0.1)
    try:
        return Image.open(p).convert("RGB")
    except Exception:
        return Image.new("RGB", (256, 256), (230, 230, 230))


def panel(kind, pts, z, W=640, H=640, center=None):
    c = center or pts
    cx = sum(px(a, b, z)[0] for a, b, *_ in c) / len(c)
    cy = sum(px(a, b, z)[1] for a, b, *_ in c) / len(c)
    x0, y0 = cx - W / 2, cy - H / 2
    im = Image.new("RGB", (W, H))
    for tx in range(int(x0 // 256), int((x0 + W) // 256) + 1):
        for ty in range(int(y0 // 256), int((y0 + H) // 256) + 1):
            im.paste(tile(kind, z, tx, ty), (int(tx * 256 - x0), int(ty * 256 - y0)))
    d = ImageDraw.Draw(im)
    for lat, lon, col, lab in sorted(pts, key=lambda p: p[2] == "red"):
        x, y = px(lat, lon, z)
        x, y = x - x0, y - y0
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=col, outline="white", width=2)
        if lab:
            d.text((x + 8, y - 9), lab, fill="black", font=FONT, stroke_width=3, stroke_fill="white")
    return im


def main():
    rows = list(csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8")))
    C = {r["site"] for r in csv.DictReader((Path(__file__).parent / "results/check.csv").open(encoding="utf-8"))}
    P = defaultdict(list)
    for r in rows:
        if r["lat"]:
            P[r["project"]].append(r)
    OUT.mkdir(exist_ok=True)
    idx = []
    projs = sorted({r["project"] for r in rows if r["site"] in C}, key=lambda p: -sum(r["site"] in C for r in P[p]))
    for i, p in enumerate(projs):
        pts = []
        for r in P[p]:
            lab = f'{float(r["elev_m"]) - float(r["dem_m"]):+.1f}' if r["elev_m"] and r["dem_m"] else ""
            pts.append((float(r["lat"]), float(r["lon"]), "red" if r["site"] in C else "royalblue", lab if r["site"] in C else ""))
        f = [q for q in pts if q[2] == "red"]
        span = max(max(px(a, b, 16)[0] for a, b, *_ in pts) - min(px(a, b, 16)[0] for a, b, *_ in pts),
                   max(px(a, b, 16)[1] for a, b, *_ in pts) - min(px(a, b, 16)[1] for a, b, *_ in pts))
        z = 16 if span < 500 else 15 if span < 1000 else 0
        # 長い工事は、外した孔を 400 px（z16）以内でまとめ、まとまりごとに 1 枚
        groups = [pts] if z else []
        if not z:
            z, left = 16, list(f)
            while left:
                c = left.pop(0)
                g = [c] + [q for q in left if abs(px(q[0], q[1], 16)[0] - px(c[0], c[1], 16)[0]) < 400 and abs(px(q[0], q[1], 16)[1] - px(c[0], c[1], 16)[1]) < 400]
                left = [q for q in left if q not in g]
                cx = sum(px(q[0], q[1], 16)[0] for q in g) / len(g); cy = sum(px(q[0], q[1], 16)[1] for q in g) / len(g)
                groups.append(g + [q for q in pts if q[2] != "red" and abs(px(q[0], q[1], 16)[0] - cx) < 300 and abs(px(q[0], q[1], 16)[1] - cy) < 300])
        for j, g in enumerate(groups):
            a, b = panel("std", g, z, center=[q for q in g if q[2] == "red"]), panel("photo", g, z, center=[q for q in g if q[2] == "red"])
            im = Image.new("RGB", (1290, 640), "white")
            im.paste(a, (0, 0))
            im.paste(b, (650, 0))
            name = f"{i:02d}" + (f"_{j}" if len(groups) > 1 else "")
            im.save(OUT / f"{name}.png")
            idx.append({"no": name, "project": p, "z": z, "flag": len([q for q in g if q[2] == "red"]), "all": len(P[p])})
    with (OUT / "index.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(idx[0].keys()))
        w.writeheader()
        w.writerows(idx)


if __name__ == "__main__":
    main()
