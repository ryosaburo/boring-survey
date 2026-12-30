"""度分秒の欄に 10 進の緯度・経度を区切って書いた柱状図を探す（例 33ﾟ 58' 6510" → 33.586510、33ﾟ 57' 98.87" → 33.579887）。
対象: data/raw の福岡市の PDF（文字が取れるもの）全部。1 ページ目の「北 緯」「東 経」の度・分・秒を読み、次の 2 通りで直す。
  dms  度＋分/60＋秒/3600（分・秒が 60 未満のときだけ成り立つ）
  dec  「度.分秒」（分 2 桁、秒は小数点を除いた数字の並び）
比べるもの: DB の今の位置（住所の代表点か、書かれた座標）からの距離。出力は decimal_dms.csv。
使い方: uv run python experiments/reports/coords_fill/decimal_dms.py"""
import csv, math, re, sqlite3, subprocess, unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parents[3]
con = sqlite3.connect(R / "data/derived/boring.db"); con.row_factory = sqlite3.Row
B = {r["borehole_id"][5:]: dict(r) for r in con.execute("select * from boreholes where borehole_id like 'city_%'")}


def txt(f): return f, unicodedata.normalize("NFKC", subprocess.run(["pdftotext", "-layout", "-l", "1", str(f), "-"], capture_output=True).stdout.decode("utf-8", "ignore"))


def grab(t, key, deg):
    m = re.search(key + r"\s*[:：]?\s*(" + deg + r")\s*[゚°度ﾟ゜]\s*([\d ]{1,4}?)\s*['′’分]\s*([\d. ]{1,9}?)\s*[\"″”秒]", t)
    return tuple(re.sub(r"\s", "", x) for x in m.groups()) if m else None


def dms(g):
    d, m, s = map(float, g); return d + m / 60 + s / 3600 if m < 60 and s < 60 else None


def dec(g): return float(g[0] + "." + g[1].zfill(2) + g[2].replace(".", ""))


km = lambda a, b, c, d: math.hypot((a - c) * 110.95, (b - d) * 92.7)
out = []
with ThreadPoolExecutor(12) as ex:
    for f, t in ex.map(txt, sorted((R / "data/raw").glob("*.pdf"))):
        b = B.get(f.name[:8]); a, o = grab(t, r"北\s*緯", "3[34]"), grab(t, r"東\s*経", "1[23]\\d")
        if not b or not a or not o: continue
        try: p, q = (dms(a), dms(o)), (dec(a), dec(o))
        except ValueError: continue
        L = (b["lat"], b["lon"]); ok = L[0] is not None
        out.append(dict(id="city_" + f.name[:8], name=b["name"], 緯度の欄="|".join(a), 経度の欄="|".join(o), 今の位置=b["pos_quality"], use=b["use_for_model"], dms_ok=b["coord_dms_ok"],
                        今の緯度=L[0], 今の経度=L[1], dec_lat=round(q[0], 6), dec_lon=round(q[1], 6),
                        今からdecまで_km=round(km(*q, *L), 3) if ok else "", 今からdmsまで_km=round(km(*p, *L), 3) if ok and None not in p else ""))
with Path(__file__).with_suffix(".csv").open("w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, list(out[0])); w.writeheader(); w.writerows(out)
bad = [r for r in out if r["今からdmsまで_km"] == ""]
print("座標の欄が読めた孔", len(out), " 度分秒として成り立たない孔", len(bad))
for r in bad: print(r["id"], r["緯度の欄"], r["経度の欄"], r["今の位置"], "use", r["use"], "dec", r["dec_lat"], r["dec_lon"], "今から", r["今からdecまで_km"], r["name"][:40])
print("度分秒でも成り立つが、今の位置が住所で dec の方が近い孔")
for r in out:
    if r not in bad and r["今の位置"] in ("address", "manual"): print(r["id"], r["緯度の欄"], r["経度の欄"], r["今の位置"], "dms", r["今からdmsまで_km"], "dec", r["今からdecまで_km"], r["name"][:40])
