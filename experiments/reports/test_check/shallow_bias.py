"""浅い地点（本当の深さ 5 m 未満）を深く推定する偏りの内訳（dev の交差検証、共有物のモデル E38/avg3_xp）。テスト用の地点は使わない。

使い方: uv run python experiments/reports/test_check/shallow_bias.py
入力:   data/exp/E38/avg3_xp/preds.csv（spatial、5 回）、data/derived/terrain_features.csv（地形分類）
出力:   experiments/reports/test_check/shallow_bias.json
数の定義:
  偏り          推定 − 本当 の平均（m、5 回の (回, 地点) をまとめて）。正は深く推定。
  近い 5 孔の平均  その回の学習の組の、同じ工事を除いた近い 5 孔の本当の深さの平均。
  一番近い孔     同じく、一番近い 1 孔の本当の深さ。
"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments/lib"))
from common import folds, load  # noqa: E402

rows = load(target="n50c3")
idx = {r["site"]: i for i, r in enumerate(rows)}
xy = np.array([[r["x"], r["y"]] for r in rows]); z = np.array([r["z"] for r in rows])
reached = np.array([r["reached"] for r in rows]); proj = np.array([r["project"] for r in rows])
TF = {r["site"]: r for r in csv.DictReader((ROOT / "data/derived/terrain_features.csv").open(encoding="utf-8"))}
lfcols = [c for c in next(iter(TF.values())) if c.startswith("lf_")]
P = [r for r in csv.DictReader((ROOT / "data/exp/E38/avg3_xp/preds.csv").open(encoding="utf-8")) if r["split"] == "spatial" and r["reached"] == "1"]
F = {s: folds(rows, "spatial", s) for s in range(5)}
recs = []
for r in P:
    i = idx[r["site"]]; f = F[int(r["seed"])]
    tr = np.where((f != f[i]) & reached & (proj != proj[i]))[0]
    o = np.argsort(cdist(xy[i:i + 1], xy[tr])[0])
    lf = next((c[3:] for c in lfcols if TF[r["site"]][c] == "1"), "none")
    recs.append((float(r["z"]), float(r["pred"]), z[tr[o[:5]]].mean(), z[tr[o[0]]], float(r["dmin_city_km"]), lf))
A = np.array([x[:5] for x in recs]); LF = np.array([x[5] for x in recs])
sh = A[:, 0] < 5
out = {"dev の地点（届いた）": int(reached.sum()), "5 m 未満の地点": int((z[reached] < 5).sum()),
       "5 m 未満の割合": round(float((z[reached] < 5).mean()), 3),
       "推定の最小（全部の (回, 地点)）": round(float(A[:, 1].min()), 2),
       "推定が 5 m 未満だった (回, 地点) の数": int((A[:, 1] < 5).sum()), "(回, 地点) の数": len(A),
       "5 m 未満：偏り": round(float((A[sh, 1] - A[sh, 0]).mean()), 2),
       "5 m 未満：近い 5 孔の平均 − 本当": round(float((A[sh, 2] - A[sh, 0]).mean()), 2),
       "5 m 未満：推定 − 近い 5 孔の平均": round(float((A[sh, 1] - A[sh, 2]).mean()), 2)}
for name, m in [("近い 5 孔の平均も 5 m 未満", sh & (A[:, 2] < 5)), ("近い 5 孔の平均が 5〜10 m", sh & (A[:, 2] >= 5) & (A[:, 2] < 10)),
                ("近い 5 孔の平均が 10 m 以上", sh & (A[:, 2] >= 10)), ("一番近い孔も 5 m 未満", sh & (A[:, 3] < 5))]:
    out[f"5 m 未満・{name}"] = {"数": int(m.sum()), "推定の平均": round(float(A[m, 1].mean()), 2) if m.any() else None,
                               "偏り": round(float((A[m, 1] - A[m, 0]).mean()), 2) if m.any() else None}
by = defaultdict(list)
for k in np.where(sh)[0]:
    by[LF[k]].append((A[k, 1] - A[k, 0], A[k, 2]))
out["5 m 未満：地形分類ごと"] = {k: {"数": len(v), "偏り": round(float(np.mean([a for a, _ in v])), 2),
                               "近い 5 孔の平均": round(float(np.mean([b for _, b in v])), 2)} for k, v in sorted(by.items(), key=lambda x: -len(x[1]))}
allby = defaultdict(list)
for k in range(len(A)):
    allby[LF[k]].append(A[k, 0] < 5)
out["地形分類ごとの 5 m 未満の割合（30 件以上）"] = {k: {"数": len(v), "5 m 未満の割合": round(float(np.mean(v)), 3)}
                                      for k, v in sorted(allby.items(), key=lambda x: -len(x[1])) if len(v) >= 30}
# 近い 5 孔の平均が浅い地点で、推定がどこまで下がるか（出発点が浅くても戻されているか）
for lo, hi in [(3, 5), (5, 7), (7, 10)]:
    m = (A[:, 2] >= lo) & (A[:, 2] < hi)
    out[f"近い 5 孔の平均 {lo}〜{hi} m の (回, 地点)"] = {"数": int(m.sum()), "本当の平均": round(float(A[m, 0].mean()), 2),
                                                 "推定の平均": round(float(A[m, 1].mean()), 2)}
(Path(__file__).parent / "shallow_bias.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
