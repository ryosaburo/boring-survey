"""近い 2 本の柱状図の支持層の深さが、距離ごとにどれだけ違うかを数える（推定の誤差の下限の目安）。
地点: dev の福岡市内で支持層に届いた地点。組は「同じ工事」「違う工事」に分ける。差の絶対値の平均・中央値（m）。
定義の違いも比べる（n50 = N 値 50 が初めて出た深さ、n50c3 = 下 3 m も続く最初の深さ）。使い方: uv run python experiments/reports/test_check/nugget.py"""
import json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R / "lib"))
from common import load  # noqa: E402
out = {"定義": __doc__}
for t in ("n50", "n50c3"):
    S = [r for r in load(target=t) if r["reached"] and r["in_city"]]
    x, y, z = (np.array([r[k] for r in S], float) for k in "xyz"); p = np.array([r["project"] for r in S])
    i, j = np.triu_indices(len(S), 1); d = np.hypot(x[i] - x[j], y[i] - y[j]) * 1000; e = abs(z[i] - z[j]); same = p[i] == p[j]; o = {"地点": len(S)}
    for a, b in ((0, 1), (1, 25), (25, 50), (50, 100), (100, 200), (200, 400), (400, 800), (800, 1600)):
        for n, m in (("同じ工事", same), ("違う工事", ~same)):
            q = m & (d >= a) & (d < b)
            if q.sum() >= 8: o[f"{a}-{b} m {n}"] = dict(組=int(q.sum()), 平均=round(float(e[q].mean()), 2), 中央=round(float(np.median(e[q])), 2))
    out[t] = o; print(t); [print("  ", k, v) for k, v in o.items()]
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
