"""テスト用の 138 地点の答え合わせ（2026-12-18）を、モデルどうしで地点ごとにそろえて比べる。

使い方: uv run python experiments/reports/test_check/analyze.py
入力:   data/exp/{E38/avg3_xp__test,E42/all_iv__test,E47/mix_sp__test}/preds.csv、data/derived/sites.csv（工事）
出力:   experiments/reports/test_check/summary.json
数の定義:
  地点      福岡市内・支持層に届いたテスト用の地点（138）。
  差        |前のモデルの誤差| − |新しいモデルの誤差| の平均（正なら新しいモデルのほうが小さい）。
  95% 区間  工事ごとに地点をまとめて復元抽出（10,000 回）した差の 2.5%・97.5% 点（同じ工事の孔は似るため工事を単位にする）。
  深さの組   本当の深さで分けた組ごとの MAE と、推定 − 本当 の平均（偏り）。
"""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
RUNS = {"前": "E38/avg3_xp__test", "差1": "E42/all_iv__test", "差2平均": "E47/mix_sp__test"}
proj = {r["site"]: r["project"] for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8"))}
P = {}
for k, r in RUNS.items():
    P[k] = {x["site"]: x for x in csv.DictReader((ROOT / "data/exp" / r / "preds.csv").open(encoding="utf-8")) if x["reached"] == "1"}
sites = sorted(P["前"])
assert all(sorted(P[k]) == sites for k in P)
z = np.array([float(P["前"][s]["z"]) for s in sites])
pj = np.array([proj[s] for s in sites])
out = {"地点": len(sites), "工事": int(len(set(pj)))}
rng = np.random.default_rng(0)
up = sorted(set(pj))
idx = {p: np.where(pj == p)[0] for p in up}
E = {}
for k in RUNS:
    pr = np.array([float(P[k][s]["pred"]) for s in sites])
    lo = np.array([float(P[k][s]["lo"]) for s in sites]); hi = np.array([float(P[k][s]["hi"]) for s in sites])
    E[k] = np.abs(pr - z)
    groups = {}
    for name, m in [("5 m 未満", z < 5), ("5〜15 m", (z >= 5) & (z < 15)), ("15〜30 m", (z >= 15) & (z < 30)), ("30 m 以上", z >= 30)]:
        groups[name] = {"数": int(m.sum()), "MAE": round(float(E[k][m].mean()), 2) if m.any() else None,
                        "偏り": round(float((pr - z)[m].mean()), 2) if m.any() else None}
    out[k] = {"MAE": round(float(E[k].mean()), 3), "中央値": round(float(np.median(E[k])), 2), "誤差 10 m 以上の地点": int((E[k] >= 10).sum()),
              "80% 区間に入った割合": round(float(((z >= lo) & (z <= hi)).mean()), 3), "区間の幅の中央値": round(float(np.median(hi - lo)), 1),
              "深さの組": groups}
for k in ["差1", "差2平均"]:
    d = E["前"] - E[k]
    bs = []
    for _ in range(10000):
        pick = np.concatenate([idx[p] for p in rng.choice(up, len(up))])
        bs.append(d[pick].mean())
    out[f"前 − {k}"] = {"差の平均": round(float(d.mean()), 3), "95% 区間（工事で復元抽出）": [round(float(np.quantile(bs, q)), 3) for q in (0.025, 0.975)],
                        "新しいほうが小さい地点の割合": round(float((d > 0).mean()), 3),
                        "差が大きい 5 地点": [{"site": sites[i], "本当": float(z[i]), "前の誤差": round(float(E['前'][i]), 2), "新の誤差": round(float(E[k][i]), 2)}
                                          for i in np.argsort(d)[:5]]}
(Path(__file__).parent / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
