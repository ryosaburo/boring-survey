"""「掘る深さの見積もり = 80% の幅の上限 + 3 m」としたとき、支持層（N 値 50 以上が 3 m 続く）まで確かめられた割合を数える。
本当の深さ z の確認には z + 3 m まで掘る必要があるので、z ≤ 上限 と同じ。交差検証（E50/with、福岡市内）とテスト（E38 の 1 回の結果を読むだけ。選ぶのには使わない）。
使い方: uv run python experiments/E52_liquefaction/upper_bound.py → upper_bound.json"""
import csv, json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
out = {"定義": __doc__}
for name, f, sp in (("交差検証", "data/exp/E50/with/preds.csv", "spatial"), ("テスト", sys.argv[1], "holdout")):
    R = [r for r in csv.DictReader((ROOT / f).open(encoding="utf-8")) if r["split"] == sp and r["reached"] == "1"]
    z, p, hi = (np.array([float(r[k]) for r in R]) for k in ("z", "pred", "hi")); o = {}
    for k, m in (("全体", z > -1), ("5 m 未満", z < 5), ("5〜15 m", (z >= 5) & (z < 15)), ("15〜30 m", (z >= 15) & (z < 30)), ("30 m 以上", z >= 30)):
        o[k] = {"数": int(m.sum()), "推定の深さ + 3 m で足りた": round(float((z <= p)[m].mean()), 3), "上限 + 3 m で足りた": round(float((z <= hi)[m].mean()), 3), "上限 − 本当の中央値": round(float(np.median((hi - z)[m])), 1)}
    out[name] = o; print(name, json.dumps(o, ensure_ascii=False))
(Path(__file__).parent / "upper_bound.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
