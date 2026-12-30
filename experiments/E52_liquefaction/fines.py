"""福岡の土質試験（KuniJiban、粒度のある試料）を、同じ位置の柱状図の土の名前と突き合わせ、
土の分類（calc.soil_class）ごとの細粒分含有率 FC（シルト分＋粘土分、または 100 − 石 − 礫 − 砂）と D50 の中央値・25〜75% を出す。
使い方: uv run python experiments/E52_liquefaction/fines.py → fines.json
突き合わせ: 試験の地点から 5 m 以内の孔で、試料の中央の深度を含む層。"""
import glob, json, math, re, sqlite3, collections
from pathlib import Path
import numpy as np
from soil import soil_class
ROOT = Path(__file__).resolve().parents[2]


def num(t, k):
    m = re.search(rf"<{k}>\s*([\d.]+)\s*</{k}>", t)
    return float(m[1]) if m else None


def dms(t, k):
    return sum(float(num(t, f"{k}_{u}") or 0) / d for u, d in (("度", 1), ("分", 60), ("秒", 3600)))


def main():
    con = sqlite3.connect(ROOT / "data/derived/boring.db")
    B = con.execute("select borehole_id, lat, lon from boreholes where lat is not null and borehole_id in (select borehole_id from layers)").fetchall()
    la, lo = np.array([b[1] for b in B]), np.array([b[2] for b in B])
    LY = collections.defaultdict(list)
    for i, a, b, s in con.execute("select borehole_id, top_m, bottom_m, soil from layers order by kind desc"):
        LY[i].append((a, b, s))
    S, st = [], collections.Counter()
    for p in sorted(glob.glob(str(ROOT / "data/kunijiban/xml/soiltest/*.xml"))):
        t = open(p, "rb").read().decode("cp932", "ignore")
        # 1 つのファイルに複数の地点があるときは、試料採取情報の番号で選ぶ
        pos = [(m.start(), m[0]) for m in re.finditer(r"<位置情報>.*?</位置情報>", t, re.S)]
        for m in re.finditer(r"<試験情報>.*?</試験情報>", t, re.S):
            x = m[0]; g, s_ = num(x, "礫分"), num(x, "砂分")
            if s_ is None or g is None: continue
            st["粒度のある試料"] += 1
            n = int(num(x, "試料採取情報") or 1)
            if n > len(pos): st["地点の番号が無い"] += 1; continue
            loc = pos[n - 1][1]
            y, xx = dms(loc, "緯度"), dms(loc, "経度")
            d = np.hypot((la - y) * 110950, (lo - xx) * 92700); k = int(d.argmin())
            if d[k] > 5: st["5 m 以内に孔が無い"] += 1; continue
            a, b = num(x, "上端深度"), num(x, "下端深度")
            if a is None: continue
            z = (a + (b or a)) / 2
            soil = next((n for u, v, n in LY[B[k][0]] if u is not None and v is not None and u <= z <= v), None)
            if not soil: st["層が無い"] += 1; continue
            fc = 100 - g - s_ - (num(x, "石分") or 0)
            S.append((soil_class(soil), soil, max(0, min(100, fc)), num(x, "D50"), z)); st["使った試料"] += 1
    out = {"定義": __doc__, "数": dict(st), "分類": {}}
    for c in sorted({s[0] for s in S}):
        v = np.array([s[2] for s in S if s[0] == c]); d5 = [s[3] for s in S if s[0] == c and s[3]]
        out["分類"][c] = {"試料": len(v), "FC25": round(float(np.percentile(v, 25)), 1), "FC": round(float(np.median(v)), 1),
                        "FC75": round(float(np.percentile(v, 75)), 1), "FC35以下": round(float((v <= 35).mean()), 2),
                        "D50": round(float(np.median(d5)), 3) if d5 else None, "D50の数": len(d5)}
    (Path(__file__).parent / "fines.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(out["数"]); [print(k, v) for k, v in out["分類"].items()]


if __name__ == "__main__":
    main()
