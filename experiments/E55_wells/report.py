"""E55 の比べ：同じ組分け・同じ地点（支持層に届いた市内）で、誤差の差（足した方 − base）を対にして数える。
区間は工事ごとの復元抽出 2,000 回の 95%。→ results/compare.json"""
import csv, json
from pathlib import Path
import numpy as np, pandas as pd
E = Path(__file__).resolve().parent; R = E.parents[1]
P = {n: pd.read_csv(R / f"data/exp/E55/{n}/preds.csv").query("reached==1").set_index(["seed", "site"]) for n in ("base", "wells", "shuf")}
S = pd.read_csv(R / "data/derived/sites.csv", dtype=str).set_index("site"); f = pd.read_csv(R / "data/derived/wells_features.csv").set_index("site")
b = P["base"]; st = b.index.get_level_values("site"); pj = S.loc[st, "project"].values; d1 = f.loc[st, "well_d1"].values
err = {n: (p.pred - p.z).abs().reindex(b.index).values for n, p in P.items()}; assert not any(np.isnan(e).any() for e in err.values())
old = pd.read_csv(R / "data/exp/E54/after/preds.csv").set_index(["seed", "site"]).pred.reindex(b.index)
out = {"定義": __doc__, "地点": int(st.nunique()), "E54/after と base の推定の差の最大": float((old - b.pred).abs().max()), "MAE": {n: round(float(e.mean()), 3) for n, e in err.items()}}
rng = np.random.default_rng(0)
for n in ("wells", "shuf"):
    d = err[n] - err["base"]; o = out[n + " − base"] = {"回ごと": [round(float(d[b.index.get_level_values("seed") == s].mean()), 3) for s in range(5)]}
    for g, q in (("全体", d1 >= 0), ("井戸まで 500 m 以内", d1 < .5), ("500 m〜1 km", (d1 >= .5) & (d1 < 1)), ("1 km より遠い", d1 >= 1)):
        t = pd.DataFrame({"p": pj[q], "d": d[q]}).groupby("p").d.agg(["sum", "count"]).values; i = rng.integers(0, len(t), (2000, len(t))); v = t[i].sum(1); v = v[:, 0] / v[:, 1]
        o[g] = {"地点": int(st[q].nunique()), "差": round(float(d[q].mean()), 3), "95%": [round(float(x), 3) for x in np.percentile(v, [2.5, 97.5])]}
(E / "results/compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(out, ensure_ascii=False))
