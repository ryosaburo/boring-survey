"""E55/confirm.py の 8 回（乱数 5〜12）の対の差（wells − base）。95% は工事ごとの復元抽出 2,000 回。→ results/confirm.json"""
import json
from pathlib import Path
import numpy as np, pandas as pd
E = Path(__file__).resolve().parent; P = E.parents[1] / "data/exp/E55/confirm"
rd = lambda n: pd.concat([pd.read_csv(P / f"{n}_{s}.csv") for s in range(5, 13)]).set_index(["seed", "site"])
b, w = rd("base"), rd("wells"); assert b.index.equals(w.index); eb, ew = (b.pred - b.z).abs(), (w.pred - w.z).abs(); d = ew - eb
t = pd.DataFrame({"p": b.project, "d": d}).groupby("p").d.agg(["sum", "count"]).values; i = np.random.default_rng(0).integers(0, len(t), (2000, len(t))); v = t[i].sum(1); v = v[:, 0] / v[:, 1]
o = {"定義": __doc__, "MAE base": round(eb.mean(), 3), "MAE wells": round(ew.mean(), 3), "差": round(d.mean(), 3), "95%": [round(x, 3) for x in np.percentile(v, [2.5, 97.5])], "回ごと": d.groupby("seed").mean().round(3).to_dict()}
(E / "results/confirm.json").write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(o, ensure_ascii=False))
