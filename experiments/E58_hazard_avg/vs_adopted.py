"""採用中のモデル（E50/with、LightGBM 3 つの平均）と、深さごとの確率のモデルを、同じ表（座標を直す前）・同じ組・同じ地点で比べる → results/vs_adopted.json"""
import json, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib")); import blend  # noqa: E402
from common import PRED_DIR
o = {"定義": __doc__}; d = pd.read_csv(PRED_DIR / "E50/with/preds.csv"); d[d.split == "ward"].to_csv(PRED_DIR / "E58/adopted_ward_0.csv", index=False)
for k, b, t, sd in (("場所と工事", "E50/with/preds.csv", "_old", range(5)), ("区", "E58/adopted_ward", "_ward_old", [0])):
    print(k); o[k] = blend.table({"base": b, **{n: f"E58/{n}{t}" for n in ("p1", "p2", "p3", "avg3")}}, [("base+avg3", ["base", "avg3"])], sd)
E = Path(__file__).parent / "results"; E.mkdir(exist_ok=True); (E / "vs_adopted.json").write_text(json.dumps(o, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
