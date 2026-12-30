"""E54 の比べ：直した表（after）と直す前の表（before）の誤差を、両方にある答え合わせの地点（支持層に届いた）で対にして比べる。
地点を分ける: 直した孔／同じ工事ではないが直した孔から 1 km 以内／それ以外。使い方: uv run python experiments/E54_fix_coords/report.py → results/compare.json"""
import csv, json, math
from pathlib import Path
import numpy as np
E = Path(__file__).resolve().parent; R = E.parents[1]
rd = lambda f: list(csv.DictReader(open(f, encoding="utf-8")))
P = {n: {(r["seed"], r["site"]): r for r in rd(R / f"data/exp/E54/{n}/preds.csv") if r["reached"] == "1"} for n in ("before", "after")}
S = {r["site"]: r for r in rd(R / "data/derived/sites.csv")}; F = [r["id"] for r in rd(R / "experiments/reports/coords_fill/decimal_dms.csv") if r["今からdmsまで_km"] == ""]
xy = lambda s: (float(S[s]["lon"]) * 92.7, float(S[s]["lat"]) * 110.95)
near = {s for s in S if S[s]["lat"] and s not in F and min(math.dist(xy(s), xy(f)) for f in F) < 1}
ks = sorted(set(P["before"]) & set(P["after"])); e = {n: np.array([abs(float(P[n][k]["pred"]) - float(P[n][k]["z"])) for k in ks]) for n in P}
out = {"定義": __doc__}
for g, m in (("全体", lambda s: True), ("直した孔", lambda s: s in F), ("直した孔から 1 km 以内のほかの孔", lambda s: s in near), ("それ以外", lambda s: s not in near and s not in F)):
    q = np.array([m(k[1]) for k in ks])
    if q.any(): out[g] = {"地点": len({k[1] for k, t in zip(ks, q) if t}), "直す前": round(float(e["before"][q].mean()), 3), "直した後": round(float(e["after"][q].mean()), 3), "差": round(float((e["after"] - e["before"])[q].mean()), 3)}
out["回ごとの差（全体）"] = [round(float(np.mean([a - b for a, b, k in zip(e["after"], e["before"], ks) if k[0] == str(s)])), 3) for s in range(5)]
new = [k for k in P["after"] if k not in P["before"]]; out["直した表にだけある地点"] = {"地点": len({k[1] for k in new}), "MAE": round(float(np.mean([abs(float(P["after"][k]["pred"]) - float(P["after"][k]["z"])) for k in new])), 2)}
(E / "results/compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in out.items():
    if k != "定義": print(k, v)
