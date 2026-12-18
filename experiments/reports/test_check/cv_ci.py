"""交差検証での差に、工事を単位にした 95% 区間を付ける（テストで差が出なかった理由を見るため）。

使い方: uv run python experiments/reports/test_check/cv_ci.py
入力:   data/exp/{E38/avg3_xp,E42/all_iv,E47/mix_sp}/preds.csv（dev の交差検証）、data/derived/sites.csv（工事）
出力:   experiments/reports/test_check/cv_ci.json
数の定義:
  地点ごとの差  |前のモデルの誤差| − |新しいモデルの誤差| を、spatial は 5 回の平均（どの地点も各回 1 度ずつ答え合わせされる）、ward は 1 回。
  95% 区間     工事を単位に地点をまとめて復元抽出（10,000 回）した、差の平均の 2.5%・97.5% 点。
  前のモデルとの比べで、5 回の分け方は同じ地点を使うので、回をまたいだ「5 回とも下がった」は独立な 5 回ではない。
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
proj = {r["site"]: r["project"] for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8"))}


def per_site(run, split):
    acc = defaultdict(list)
    z = {}
    for r in csv.DictReader((ROOT / "data/exp" / run / "preds.csv").open(encoding="utf-8")):
        if r["split"] == split and r["reached"] == "1":
            acc[r["site"]].append(abs(float(r["pred"]) - float(r["z"])))
            z[r["site"]] = float(r["z"])
    return {s: np.mean(v) for s, v in acc.items()}, z


out = {}
rng = np.random.default_rng(0)
for split in ["spatial", "ward"]:
    base, z = per_site("E38/avg3_xp", split)
    for run in ["E42/all_iv", "E47/mix_sp"]:
        new, _ = per_site(run, split)
        sites = sorted(set(base) & set(new))
        d = np.array([base[s] - new[s] for s in sites])
        pj = np.array([proj[s] for s in sites])
        up = np.unique(pj)
        idx = {p: np.where(pj == p)[0] for p in up}
        bs = [d[np.concatenate([idx[p] for p in rng.choice(up, len(up))])].mean() for _ in range(10000)]
        zz = np.array([z[s] for s in sites])
        by = {}
        for name, m in [("5 m 未満", zz < 5), ("5〜15 m", (zz >= 5) & (zz < 15)), ("15〜30 m", (zz >= 15) & (zz < 30)), ("30 m 以上", zz >= 30)]:
            by[name] = {"数": int(m.sum()), "差の平均": round(float(d[m].mean()), 3)}
        out[f"{split} 前 − {run}"] = {"地点": len(sites), "工事": int(len(up)), "差の平均": round(float(d.mean()), 3),
                                     "95% 区間（工事で復元抽出）": [round(float(np.quantile(bs, q)), 3) for q in (0.025, 0.975)],
                                     "新しいほうが小さい地点の割合": round(float((d > 0).mean()), 3), "深さの組ごとの差": by}
(Path(__file__).parent / "cv_ci.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
