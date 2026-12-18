"""E39 の run を、誤差の大きかった地点の組ごとに基準（E38/avg3_xp）と比べる。

使い方: uv run python experiments/E39_change_feats/analyze.py E39/photo E39/ext ...
入力:   data/exp/<実験>/<run>/preds.csv（spatial、5 回）、data/derived/spt_depths.csv・terrain_features.csv
組:     本当の深さ（5 m 未満・30 m 以上）、支持層の下に軟らかい層（soft_below50=1）、
        地形分類で盛土地・埋立地（lfa_盛土地・埋立地=1）
数:     組ごとの MAE（5 回分の (回, 地点) をまとめた平均）。答え合わせの (回, 地点) が基準とそろうことを確かめる。
出力:   experiments/E39_change_feats/results/groups.json
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data/derived"
SP = {r["site"]: r for r in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
TF = {r["site"]: r for r in csv.DictReader((D / "terrain_features.csv").open(encoding="utf-8"))}


def preds(run):
    P = [p for p in csv.DictReader((ROOT / "data/exp" / run / "preds.csv").open(encoding="utf-8")) if p["split"] == "spatial" and p["reached"] == "1"]
    return {(p["seed"], p["site"]): (float(p["z"]), float(p["pred"])) for p in P}


GROUPS = {
    "全体": lambda s, z: True,
    "5 m 未満": lambda s, z: z < 5,
    "30 m 以上": lambda s, z: z >= 30,
    "20 m 以上": lambda s, z: z >= 20,
    "下に軟らかい層": lambda s, z: SP.get(s, {}).get("soft_below50") == "1",
    "盛土地・埋立地": lambda s, z: TF.get(s, {}).get("lfa_盛土地・埋立地") == "1",
}
ref = preds("E38/avg3_xp")
out = {}
for run in ["E38/avg3_xp"] + sys.argv[1:]:
    P = preds(run)
    assert set(P) == set(ref), run
    out[run] = {}
    for g, fn in GROUPS.items():
        ks = [k for k in ref if fn(k[1], ref[k][0])]
        e = np.array([abs(P[k][1] - P[k][0]) for k in ks])
        out[run][g] = {"n": len(ks) // 5, "MAE": round(float(e.mean()), 3)}
(ROOT / "experiments/E39_change_feats/results").mkdir(parents=True, exist_ok=True)
(ROOT / "experiments/E39_change_feats/results/groups.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("run".ljust(16), *[g.ljust(10) for g in GROUPS])
for run, v in out.items():
    print(run.ljust(16), *[f"{v[g]['MAE']:.2f}".ljust(10) for g in GROUPS])
print("n".ljust(16), *[str(out['E38/avg3_xp'][g]['n']).ljust(10) for g in GROUPS])
