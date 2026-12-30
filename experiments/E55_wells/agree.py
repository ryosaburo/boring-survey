"""井戸の岩の上面と、近くのボーリングの支持層の深さ（学習側の地点だけ）がどれだけ合うか。→ results/agree.json"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
rows = [r for r in common.load(target="n50c3") if r["reached"]]; f = pd.read_csv(common.D / "wells_features.csv").set_index("site"); out = {"定義": __doc__}
for a, b in ((0, .3), (.3, .6), (.6, 1), (1, 2)):
    q = [(r["z"], f.at[r["site"], "well_rock1"]) for r in rows if a <= f.at[r["site"], "well_d1"] < b]; z, w = np.array(q).T
    out[f"{a}〜{b} km"] = {"地点": len(z), "順位相関": round(float(pd.Series(z).corr(pd.Series(w), method="spearman")), 2), "差の絶対値の平均": round(float(np.abs(z - w).mean()), 2), "全地点の中央値で答えたとき": round(float(np.abs(z - np.median([r["z"] for r in rows])).mean()), 2)}
(Path(__file__).parent / "results/agree.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(out, ensure_ascii=False, indent=1))
