"""250 m の格子で、隣り合う点（250 m 以内）の推定の差 |Δpred| の分布。任意の地点を一番近い格子の点で代わりに見せたときの目安。
使い方: uv run python experiments/reports/grid/adjacent_diff.py  入力: release/grid.json  出力: 標準出力と adjacent_diff.json"""
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
ROOT = Path(__file__).resolve().parents[3]
g = json.loads((ROOT / "release/grid.json").read_text(encoding="utf-8")); c = g["columns"]
R = np.array([[r[c.index(k)] for k in ("lat", "lon", "pred_m")] for r in g["rows"]], float)
xy = np.c_[(R[:, 1] - 130.4) * 111.32 * np.cos(np.radians(33.6)), (R[:, 0] - 33.6) * 110.95]
pr = cKDTree(xy).query_pairs(0.26, output_type="ndarray")
d = np.abs(R[pr[:, 0], 2] - R[pr[:, 1], 2])
out = {"隣り合う組": int(len(pr)), "差の百分位 50/75/90/95/99（m）": np.percentile(d, [50, 75, 90, 95, 99]).round(2).tolist(),
       "差が 5 m 以上の割合": round(float((d >= 5).mean()), 3)}
(Path(__file__).parent / "adjacent_diff.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print(out)
