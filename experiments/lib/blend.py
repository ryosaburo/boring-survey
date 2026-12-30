"""保存した推定どうしを、同じ組分け・同じ地点で比べ、混ぜた推定（決めた重みの平均）も数える。
使い方: blend.table({名前: 読み方}, [(名前, [混ぜる名前])], seeds)。95% は工事ごとの復元抽出 2,000 回、base との差。"""
import numpy as np, pandas as pd
from common import PRED_DIR


def read(spec, seeds):
    if spec.endswith("preds.csv"): d = pd.read_csv(PRED_DIR / spec); d = d[(d.split == "spatial") & d.seed.isin(seeds)]
    else: d = pd.concat([pd.read_csv(PRED_DIR / f"{spec}_{s}.csv") for s in seeds])
    if "reached" in d: d = d[d.reached == 1]
    return d.set_index(["seed", "site"])


def table(specs, mixes, seeds, base="base", verbose=True):
    D = {n: read(s, seeds) for n, s in specs.items()}; b = D[base]; P = {n: d.pred.reindex(b.index) for n, d in D.items()}
    assert not any(p.isna().any() for p in P.values())
    for n, parts in mixes: P[n] = sum(P[q] for q in parts) / len(parts)
    S = pd.read_csv(PRED_DIR.parents[0] / "derived/sites.csv", dtype=str).set_index("site").project
    pj = S.loc[b.index.get_level_values("site")].values; z = b.z.values; e0 = np.abs(P[base].values - z); rng = np.random.default_rng(0); out = {}
    for n, p in P.items():
        e = np.abs(p.values - z); d = e - e0; t = pd.DataFrame({"p": pj, "d": d}).groupby("p").d.agg(["sum", "count"]).values; i = rng.integers(0, len(t), (2000, len(t))); v = t[i].sum(1); v = v[:, 0] / v[:, 1]
        g = pd.Series(d, b.index).groupby("seed").mean()
        out[n] = {"MAE": round(e.mean(), 3), "差": round(d.mean(), 3), "95%": [round(float(x), 3) for x in np.percentile(v, [2.5, 97.5])], "下がった回": f"{int((g < 0).sum())}/{len(g)}", "5m以内": round(float((e <= 5).mean()), 3), "20m超のMAE": round(float(e[z > 20].mean()), 2)}
        if verbose: print(f"{n:28s}", out[n])
    return out
