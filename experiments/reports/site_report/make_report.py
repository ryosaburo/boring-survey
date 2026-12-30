"""調査前の 1 枚レポートの見本を作る（1 地点 = 1 ページの HTML）。
使い方: uv run --with pillow python experiments/reports/site_report/make_report.py [孔の id] → data/artifacts/site_report/index.html と report.json
地点: テスト用に取り分けた孔。推定は、その孔も同じ工事の孔も学習に使っていないモデルの値（data/exp/E38/avg3_xp__test、2026-12-18 に 1 回だけ回した結果）。
  見本の選び方: テスト地点のうち市の建物の工事 18 本を、誤差が全体の中央値（3.0 m）に近い順に並べ、集合住宅で一番近いもの（全体で 2 番目）。
近くの柱状図: 同じ工事を除き、近い順。同じ工事からは 1 本、50 m 以内に重なる孔も 1 本だけ。
ハザード: ハザードマップポータルサイトのオープンデータのタイル（z = 17）で、その地点の画素の色を凡例と照らす。"""
import base64, csv, datetime, html, io, json, math, sqlite3, sys, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
H = Path(__file__).resolve().parent; ROOT = H.parents[2]
sys.path[:0] = [str(ROOT / "experiments/E52_liquefaction"), str(ROOT / "experiments/features")]
from calc import holes, TARGET  # noqa: E402
from soil import soil_class  # noqa: E402
import terrain  # noqa: E402
SITE = sys.argv[1] if len(sys.argv) > 1 else "city_bce9759c"
PLACE = "福岡市博多区大井 公営住宅の新築地点"
OUT = ROOT / "data/artifacts/site_report"; OUT.mkdir(parents=True, exist_ok=True)
E = lambda s: html.escape(str(s))  # noqa: E731
DEPTH = {(255, 255, 179): "0.1〜0.3 m", (247, 245, 169): "0.1〜0.5 m", (248, 225, 166): "0.5〜1 m", (255, 216, 192): "0.5〜3 m", (255, 183, 183): "3〜5 m",
         (255, 145, 145): "5〜10 m", (242, 133, 201): "10〜20 m", (220, 122, 220): "20 m 以上"}
HZ = [("洪水（想定最大規模）", ["01_flood_l2_shinsuishin_data"]), ("内水（下水があふれる浸水）", ["02_naisui_data"]), ("高潮（想定最大規模）", ["03_hightide_l2_shinsuishin_data"]),
      ("津波", ["04_tsunami_newlegend_data"]), ("土砂災害警戒区域", ["05_kyukeishakeikaikuiki", "05_dosekiryukeikaikuiki", "05_jisuberikeikaikuiki"])]


def tile(url, la, lo, z):
    n = 2 ** z; x = (lo + 180) / 360 * n; y = (1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n
    try: b = urllib.request.urlopen(url.format(z=z, x=int(x), y=int(y)), timeout=15).read()
    except urllib.error.HTTPError as e:
        if e.code == 404: return None, 0, 0
        raise
    return Image.open(io.BytesIO(b)).convert("RGBA"), int(x % 1 * 256), int(y % 1 * 256)


def hazard(la, lo):
    out = []
    for name, ks in HZ:
        v = "想定区域の外（またはデータなし）"
        for k in ks:
            im, x, y = tile("https://disaportaldata.gsi.go.jp/raster/" + k + "/{z}/{x}/{y}.png", la, lo, 17)
            if im and im.getpixel((x, y))[3] > 200:
                c = im.getpixel((x, y))[:3]
                if k.startswith("05"): v = "区域の中"
                else:
                    q = min(DEPTH, key=lambda t: sum((a - b) ** 2 for a, b in zip(t, c))); assert sum((a - b) ** 2 for a, b in zip(q, c)) < 30, (k, c)
                    v = "深さ " + DEPTH[q]
        out.append((name, v))
    return out


def basemap(la, lo, pts, z=15, w=760, h=520):
    n = 2 ** z; f = lambda a, b: ((b + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(a))) / math.pi) / 2 * n * 256)  # noqa: E731
    cx, cy = f(la, lo); x0, y0 = cx - w / 2, cy - h / 2; I = Image.new("RGB", (w, h), "white")
    for tx in range(int(x0 // 256), int((x0 + w) // 256) + 1):
        for ty in range(int(y0 // 256), int((y0 + h) // 256) + 1):
            b = urllib.request.urlopen(f"https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{tx}/{ty}.png", timeout=15).read()
            I.paste(Image.open(io.BytesIO(b)).convert("RGB"), (int(tx * 256 - x0), int(ty * 256 - y0)))
    b = io.BytesIO(); I.save(b, "PNG", optimize=True)
    P = [(f(a, c)[0] - x0, f(a, c)[1] - y0) for a, c in pts]
    return base64.b64encode(b.getvalue()).decode(), P, 156543.03 * math.cos(math.radians(la)) / n


SOIL = {"fill": ("埋土・盛土", "#b9aa94"), "clay": ("粘土・シルト", "#7f9c93"), "silty_sand": ("シルト混じりの砂", "#d9c07c"), "sand": ("砂", "#ecd28a"), "sand_gravelly": ("礫混じりの砂", "#dba85e"),
        "gravel": ("礫", "#c58448"), "masa": ("風化した岩（マサなど）", "#b4775c"), "rock": ("岩", "#7d5548"), "other": ("その他", "#c9c9c4")}


def main():
    con = sqlite3.connect(ROOT / "data/derived/boring.db"); con.row_factory = sqlite3.Row
    B = {b["borehole_id"]: b for b in con.execute("select * from boreholes where lat is not null")}
    s = B[SITE]; la, lo = s["lat"], s["lon"]
    r = next(x for x in csv.DictReader((ROOT / "data/exp/E38/avg3_xp__test/preds.csv").open(encoding="utf-8")) if x["site"] == SITE)
    z, pred, plo, phi = (float(r[k]) for k in ("z", "pred", "lo", "hi"))
    sup = {x["borehole_id"]: x for x in con.execute("select * from support_layer where definition='n50_cont3m'")}
    dist = lambda b: math.hypot((b["lat"] - la) * 110950, (b["lon"] - lo) * 92700)  # noqa: E731
    G = {h["id"]: h for h in holes()[0]}; near, used = [], {s["project_key"]}
    for b in sorted(B.values(), key=dist):
        if b["project_key"] in used or (b["coord_dms_ok"] == 0 and b["pos_quality"] == "written"): continue
        if any(math.hypot((b["lat"] - q["lat"]) * 110950, (b["lon"] - q["lon"]) * 92700) < 50 for q in near): continue
        ly = con.execute("select * from layers where borehole_id=? order by kind desc, seq", (b["borehole_id"],)).fetchall()
        kinds = [x["kind"] for x in ly]; ly = [x for x in ly if x["kind"] == ("soil" if "soil" in kinds else "engineering") and x["bottom_m"] is not None]
        sp = [x for x in con.execute("select * from spt where borehole_id=? order by seq", (b["borehole_id"],)) if x["depth_m"] is not None and x["n_value"] is not None]
        if not ly or len(sp) < 3: continue
        used.add(b["project_key"]); q = dict(b); u = sup.get(b["borehole_id"])
        q.update(d=dist(b), layers=[(x["top_m"], x["bottom_m"], x["soil"]) for x in ly], spt=[(x["depth_m"], x["n_value"]) for x in sp],
                 sup=u["depth_m"] if u and u["reached"] == 1 else None, gw=G.get(b["borehole_id"], {}).get("gw"))
        if q["gw"] is None: q["sand"] = None
        else: q["sand"] = sum(max(0, min(20, y) - max(x, q["gw"])) for x, y, n in q["layers"] if soil_class(n) in TARGET)
        near.append(q)
        if len(near) == 5: break
    P0 = json.loads((ROOT / "experiments/E52_liquefaction/obs2005.json").read_text(encoding="utf-8"))["点"]
    boil = min(math.hypot((a - la) * 110950, (b - lo) * 92700) for a, b in P0)
    lf = [terrain.landform(k, la, lo) for k in ("experimental_landformclassification1", "experimental_landformclassification2")]
    hz = hazard(la, lo); png, pts, mpp = basemap(la, lo, [(la, lo)] + [(q["lat"], q["lon"]) for q in near])
    ub = json.loads((ROOT / "experiments/E52_liquefaction/upper_bound.json").read_text(encoding="utf-8"))["テスト"]
    J = dict(site=SITE, name=s["name"], z=z, pred=pred, lo=plo, hi=phi, landform=lf, hazard=hz, boil_m=round(boil), gw=s["groundwater_m"],
             near=[{k: q[k] for k in ("borehole_id", "name", "d", "sup", "gw", "sand", "total_depth_m", "source_url", "lat", "lon", "elevation_m", "dem_m", "layers", "spt")} for q in near], ub=ub, mpp=mpp, pts=pts, date=str(datetime.date.today()))
    (OUT / "report.json").write_text(json.dumps(J, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "map.b64").write_text(png)
    print(json.dumps({k: v for k, v in J.items() if k not in ("near", "ub")}, ensure_ascii=False))
    for q in near: print(q["borehole_id"], q["name"][:40], round(q["d"]), "支持", q["sup"], "水位", q["gw"], "砂", q["sand"], "長さ", q["total_depth_m"], "標高", q["elevation_m"], q["dem_m"], [(a, b, n) for a, b, n in q["layers"]][:20])


if __name__ == "__main__":
    main()
