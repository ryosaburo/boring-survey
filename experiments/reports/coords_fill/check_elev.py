"""候補の位置で、柱状図に書かれた孔口標高と 5 m 標高（国土地理院）を比べる。
使い方: uv run python experiments/reports/coords_fill/check_elev.py
入力:   candidates.csv、data/derived/boring.db（elevation_written_m）
出力:   check_elev.csv（孔ごと）と標準出力（工事ごと）
読み方: 書かれた標高が 2 m 以下の孔は、その場の仮の基準（±0 m など）のことが多いので比べない。
        3 m 以内なら合う、それより大きければ位置か基準を疑う。
"""
import csv, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments/features"))
from terrain import elev  # noqa: E402
OUT = Path(__file__).parent
con = sqlite3.connect(ROOT / "data/derived/boring.db")
W = {r[0]: r[1] for r in con.execute("select borehole_id, elevation_written_m from boreholes")}
rows = []
for c in csv.DictReader((OUT / "candidates.csv").open(encoding="utf-8")):
    if not c["lat"]:
        continue
    dem = float(elev([float(c["lat"])], [float(c["lon"])])[0])
    for bid in c["ids"].split():
        w = W.get(bid)
        judge = "比べない（基準が仮の可能性）" if w is None or w <= 2 else ("合う" if abs(w - dem) <= 3 else "合わない")
        rows.append({"id": bid, "project": c["project"], "level": c["level"], "written_m": w, "dem_m": round(dem, 1), "judge": judge})
with (OUT / "check_elev.csv").open("w", encoding="utf-8", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
seen = {}
for r in rows:
    seen.setdefault(r["project"], []).append(r)
for p, rs in seen.items():
    print(f'{rs[0]["level"]:6} {p[:26]:26} DEM {rs[0]["dem_m"]:>6}  書かれた {[x["written_m"] for x in rs]}  {sorted({x["judge"] for x in rs})}')
from collections import Counter
print(Counter(r["judge"] for r in rows))
