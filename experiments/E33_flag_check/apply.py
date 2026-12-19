"""E33 の分類から、学習の表（scripts/build_dataset.py）に入れる上書きの表を作る。

使い方: uv run python experiments/E33_flag_check/apply.py   （そのあと python3 scripts/build_dataset.py）
入力:   results/verdict.csv
出力:   data/derived/site_overrides.csv（site, kind, lat, lon, dem_m）
  kind=move          分類 1。緯度経度を直し、5 m 標高（dem5a のタイル）を直した位置で引き直す
  kind=local_bm      分類 2。孔口標高は仮の基準とみなす（elev_local_bm=1）
  kind=ground_changed 分類 4。flag_elev=1 のまま（学習にだけ）。今の地面からの深さに直す run で使う
"""
import csv
import sys
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parents[1]
sys.path.insert(0, str(ROOT / "experiments" / "features"))
from terrain import elev  # noqa: E402

KIND = {"1": "move", "2": "local_bm", "4": "ground_changed"}
out = []
for v in csv.DictReader((H / "results/verdict.csv").open(encoding="utf-8")):
    k = KIND.get(v["分類"][0])
    if not k:
        continue
    r = {"site": v["site"], "kind": k, "lat": "", "lon": "", "dem_m": ""}
    if k == "move":
        r["lat"], r["lon"] = v["直した緯度"], v["直した経度"]
        r["dem_m"] = round(float(elev([float(r["lat"])], [float(r["lon"])])[0]), 2)
    out.append(r)
with (ROOT / "data/derived/site_overrides.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
print(len(out), sum(r["kind"] == "move" for r in out), sum(r["kind"] == "local_bm" for r in out))
