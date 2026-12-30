"""支持層（N 値 50 以上が下 3 m も続く最初の深さ）が浅い孔と深い孔で、支持層の土と、その上の土を比べる。
使い方: uv run python scripts/build_db.py; uv run python experiments/reports/test_check/shallow_soil.py
入力:   data/derived/boring.db（layers は土質。KuniJiban は土質岩種区分、福岡市は柱状図の土質名）、data/derived/sites.csv（区）
出力:   experiments/reports/test_check/shallow_soil.json
数の定義:
  孔        支持層に届いた孔（福岡市内、in_city=1）。
  支持層の土  支持層の深さ + 0.5 m を含む層の土質名を、下の語で大きく分けたもの。
  上の土      地表から支持層までの層のうち、一番厚い層の土質名を同じく分けたもの。
"""
import json, sqlite3, csv, re
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
con = sqlite3.connect(ROOT / "data/derived/boring.db")
KIND = [("岩", r"岩|花崗|頁|砂岩|泥岩|礫岩|片岩|安山|玄武|チャート|凝灰"), ("風化した岩・まさ土", r"まさ|真砂|マサ|風化"),
        ("礫", r"礫|れき|レキ|玉石"), ("砂", r"砂"), ("粘土・シルト", r"粘|シルト|ローム"), ("埋土・盛土", r"埋|盛土|表土")]
def kind(s):
    s = s or ""
    if re.search(r"まさ|真砂|マサ|風化", s): return "風化した岩・まさ土"
    for k, pat in KIND:
        if re.search(pat, s): return k
    return "その他・不明"
ward = {r["site"]: r.get("ward", "") for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8-sig"))}
rows = con.execute("""SELECT s.borehole_id, s.depth_m FROM support_layer s JOIN boreholes b USING(borehole_id)
                      WHERE s.definition='n50_cont3m' AND s.reached=1 AND b.in_city=1""").fetchall()
out = {}
groups = {"5 m 未満": lambda d: d < 5, "5〜15 m": lambda d: 5 <= d < 15, "15 m 以上": lambda d: d >= 15}
for g, f in groups.items():
    sup, top = Counter(), Counter()
    n = 0
    for bid, d in rows:
        if not f(d): continue
        L = con.execute("SELECT top_m, bottom_m, soil FROM layers WHERE borehole_id=? AND kind='soil' ORDER BY seq", (bid,)).fetchall()
        if not L: continue
        n += 1
        hit = next((s for t, b, s in L if t is not None and b is not None and t <= d + 0.5 < b), None)
        sup[kind(hit)] += 1
        above = [(min(b, d) - t, s) for t, b, s in L if t is not None and b is not None and t < d]
        if above: top[kind(max(above)[1])] += 1
    out[g] = {"孔": n, "支持層の土": dict(sup.most_common()), "上の一番厚い土": dict(top.most_common())}
(Path(__file__).parent / "shallow_soil.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
