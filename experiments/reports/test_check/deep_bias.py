"""深い地点（本当の深さ 15 m 以上）で浅く推定する偏りの内訳（dev の交差検証、共有物のモデル E38/avg3_xp）。テスト用の地点は使わない。

使い方: uv run python experiments/reports/test_check/deep_bias.py
入力:   data/exp/E38/avg3_xp/preds.csv（spatial、5 回）、data/derived/terrain_features.csv（地形分類）、sites.csv・spt_depths.csv
出力:   experiments/reports/test_check/deep_bias.json
数の定義:
  偏り        推定 − 本当 の平均（m、5 回の (回, 地点) をまとめて）。負は浅く推定。
  近い孔の平均  その回の学習の組の、同じ工事を除いた近い 5 孔の本当の深さの平均（推定の出発点がすでに浅いかを見る）。
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[3]
import sys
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
    i = idx[r["site"]]; s = int(r["seed"]); f = F[s]
    tr = np.where((f != f[i]) & reached & (proj != proj[i]))[0]
    d = cdist(xy[i:i + 1], xy[tr])[0]
    nb = z[tr[np.argsort(d)[:5]]].mean()
    lf = next((c[3:] for c in lfcols if TF[r["site"]][c] == "1"), "none")
    recs.append((float(r["z"]), float(r["pred"]), nb, float(r["dmin_city_km"]), lf))
A = np.array([(a, b, c, d) for a, b, c, d, _ in recs]); LF = np.array([x[4] for x in recs])
out = {}
for name, m in [("5 m 未満", A[:, 0] < 5), ("5〜15 m", (A[:, 0] >= 5) & (A[:, 0] < 15)), ("15〜30 m", (A[:, 0] >= 15) & (A[:, 0] < 30)), ("30 m 以上", A[:, 0] >= 30)]:
    out[name] = {"(回, 地点) の数": int(m.sum()), "偏り（推定 − 本当）": round(float((A[m, 1] - A[m, 0]).mean()), 2),
                 "近い 5 孔の平均 − 本当": round(float((A[m, 2] - A[m, 0]).mean()), 2),
                 "推定 − 近い 5 孔の平均": round(float((A[m, 1] - A[m, 2]).mean()), 2)}
deep = A[:, 0] >= 15
out["15 m 以上：近い 5 孔の平均が 15 m 未満の割合"] = round(float((A[deep, 2] < 15).mean()), 3)
for name, m in [("近い 5 孔の平均が 15 m 未満", deep & (A[:, 2] < 15)), ("近い 5 孔の平均が 15 m 以上", deep & (A[:, 2] >= 15))]:
    out[f"15 m 以上・{name}"] = {"数": int(m.sum()), "偏り": round(float((A[m, 1] - A[m, 0]).mean()), 2)}
by = defaultdict(list)
for k in np.where(deep)[0]:
    by[LF[k]].append(A[k, 1] - A[k, 0])
out["15 m 以上：地形分類ごとの偏り（10 件以上）"] = {k: {"数": len(v), "偏り": round(float(np.mean(v)), 2)} for k, v in sorted(by.items(), key=lambda x: -len(x[1])) if len(v) >= 10}
for name, m in [("250 m 以内", A[:, 3] < 0.25), ("250 m〜1 km", (A[:, 3] >= 0.25) & (A[:, 3] < 1)), ("1 km より遠い", A[:, 3] >= 1)]:
    out[f"15 m 以上・孔まで {name}"] = {"数": int((deep & m).sum()), "偏り": round(float((A[deep & m, 1] - A[deep & m, 0]).mean()), 2)}
(Path(__file__).parent / "deep_bias.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))

# 診断だけ（モデルの選び方には使わない）：テスト用の 15〜30 m の地点のまわりの学習の孔（dev、別の工事）の深さ
rows_all = load(part="all", target="n50c3")
dev = np.array([r["part"] == "dev" and r["reached"] for r in rows_all])
xa = np.array([[r["x"], r["y"]] for r in rows_all]); za = np.array([r["z"] for r in rows_all]); pa = np.array([r["project"] for r in rows_all])
T = [r for r in csv.DictReader((ROOT / "data/exp/E38/avg3_xp__test/preds.csv").open(encoding="utf-8")) if r["reached"] == "1"]
ia = {r["site"]: i for i, r in enumerate(rows_all)}
res = []
for r in T:
    i = ia[r["site"]]
    tr = np.where(dev & (pa != pa[i]))[0]
    nb = za[tr[np.argsort(cdist(xa[i:i + 1], xa[tr])[0])[:5]]].mean()
    res.append((float(r["z"]), float(r["pred"]), nb))
R = np.array(res)
m = (R[:, 0] >= 15) & (R[:, 0] < 30)
out["診断：テストの 15〜30 m の地点"] = {"数": int(m.sum()), "偏り": round(float((R[m, 1] - R[m, 0]).mean()), 2),
                                  "近い 5 孔の平均が 15 m 未満の割合": round(float((R[m, 2] < 15).mean()), 3),
                                  "近い 5 孔の平均 − 本当": round(float((R[m, 2] - R[m, 0]).mean()), 2),
                                  "工事の数": len({pa[ia[r["site"]]] for r, k in zip(T, m) if k}),
                                  "区ごとの数": {str(w): int(sum(1 for r, k in zip(T, m) if k and rows_all[ia[r["site"]]]["ward"] == w))
                                             for w in sorted({rows_all[ia[r["site"]]]["ward"] for r, k in zip(T, m) if k})}}
md = (A[:, 0] >= 15) & (A[:, 0] < 30)
out["比べ：dev の 15〜30 m で近い 5 孔の平均が 15 m 未満の割合"] = round(float((A[md, 2] < 15).mean()), 3)
(Path(__file__).parent / "deep_bias.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if "診断" in k or "比べ" in k}, ensure_ascii=False, indent=1))
