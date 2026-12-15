"""E30 の前に：保存した推定（spatial、5 回）を平均すると MAE が下がるかを数える（モデルは回さない）。

使い方: uv run python experiments/E30_avg_variants/posthoc.py
入力:   data/exp/<run>/preds.csv（下の RUNS）
出力:   experiments/E30_avg_variants/results/posthoc.json
数えるもの: E16/both を含む 1〜4 個の run の組ごとに、地点ごとの推定を平均した MAE（回ごと → 5 回の平均）と、
            E16/both との差（回ごとの差の平均・標準偏差・下がった回数）。答え合わせは支持層に届いた地点で、どの run にもある地点×回。
注意: 組は結果を見てから選ぶことになるので、ここでいちばん下がった組の値は、そのまま成績としては使わない。
"""
import csv
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUNS = ["E16/both", "E22/both_flag", "E21/wide_a", "E25/rot", "E23/k4k16", "E22/both_flag_cens", "E24/drop"]


def load(r):
    P = {}
    for x in csv.DictReader(open(ROOT / "data" / "exp" / r / "preds.csv", encoding="utf-8")):
        if x["split"] == "spatial" and x["reached"] == "1":
            P[(x["seed"], x["site"])] = (float(x["pred"]), float(x["z"]))
    return P


def main():
    P = {r: load(r) for r in RUNS}
    keys = sorted(set.intersection(*[set(p) for p in P.values()]))

    def mae(rs):
        e = defaultdict(list)
        for k in keys:
            e[k[0]].append(abs(np.mean([P[r][k][0] for r in rs]) - P[rs[0]][k][1]))
        return np.array([np.mean(e[s]) for s in sorted(e)])
    base = mae(["E16/both"])
    out = []
    for n in (1, 2, 3, 4):
        for rs in itertools.combinations(RUNS, n):
            if "E16/both" not in rs:
                continue
            v = mae(list(rs))
            d = base - v
            out.append({"組": list(rs), "MAE": round(float(v.mean()), 3), "差の平均": round(float(d.mean()), 3),
                        "差の標準偏差": round(float(d.std(ddof=1)), 3) if n > 1 else 0.0, "下がった回数": f"{int((d > 0).sum())}/{len(d)}"})
    out.sort(key=lambda x: x["MAE"])
    res = {"定義": __doc__.strip(), "地点×回": len(keys), "組": out}
    (ROOT / "experiments" / "E30_avg_variants" / "results" / "posthoc.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for x in out[:8]:
        print(x)


if __name__ == "__main__":
    main()
