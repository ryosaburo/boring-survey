"""E61 のまとめ：同じ地点で候補と採用中のモデルを比べる。95% は工事ごとの復元抽出 5,000 回。→ results/test.json"""
import csv, datetime, json, sys
from pathlib import Path
import numpy as np, pandas as pd
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parents[0] / "lib")); from common import PRED_DIR  # noqa: E402
P = PRED_DIR
def cv(p): return pd.concat([pd.read_csv(P / f"{p}_{s}.csv") for s in range(5)]).query("reached==1").set_index(["seed", "site"])
def mix(A, B):
    B = B.reindex(A.index); assert B.pred.notna().all() and np.allclose(A.z, B.z)
    m = (A.pred + B.pred) / 2; return m, np.maximum(((A.pred - A.lo) + (B.pred - B.lo)) / 2, .5), np.maximum(((A.hi - A.pred) + (B.hi - B.pred)) / 2, .5)
A = cv("E56/depth"); m, dn, up = mix(A, cv("E58/p2")); k = float(np.quantile(np.where(A.z < m, (m - A.z) / dn, (A.z - m) / up), .8))
b, b1, b2, h, t = (pd.read_csv(P / f"E61/{n}.csv").query("reached==1").set_index("site") for n in ("base0", "base1", "base2", "haz", "tab"))
for q in ("pred", "lo", "hi"): b[q] = (b[q] + b1[q] + b2[q]) / 3
m, dn, up = mix(t, h); h, t = h.reindex(b.index), t.reindex(b.index); m, dn, up = (v.reindex(b.index) for v in (m, dn, up)); assert m.notna().all()
c = b.assign(pred=m, lo=np.maximum(m - k * dn, 0), hi=m + k * up)
old = pd.read_csv(P / "E38/avg3_xp__test/preds.csv"); old = set(old[old.reached.astype(str).isin(["1", "True"])].site)
o = {"定義": __doc__, "幅の倍率（dev で決めた）": round(k, 3)}; rng = np.random.default_rng(0)
for nm, S in (("主：前回と同じ地点", b.index.isin(list(old))), ("参考：足した地点も", np.ones(len(b), bool)), ("参考：足した地点だけ", ~b.index.isin(list(old)))):
    r = {"地点": int(S.sum()), "工事": int(b.project[S].nunique())}; e0 = (b.pred - b.z).abs()[S]
    for n, d in (("採用中", b), ("深さごとの確率だけ", h), ("TabPFN だけ", t), ("候補", c)):
        d = d[S]; e = (d.pred - d.z).abs(); q = d.z; v = {"MAE": e.mean(), "中央値": e.median(), "5m以内": (e <= 5).mean(), "80%に入った": ((q >= d.lo) & (q <= d.hi)).mean(), "幅の中央値": (d.hi - d.lo).median(), "MAE 15m以下": e[q <= 15].mean(), "MAE 15〜30m": e[(q > 15) & (q <= 30)].mean(), "MAE 30m超": e[q > 30].mean(), "偏り": (d.pred - q).mean()}
        g = (e - e0).groupby(d.project).agg(["sum", "count"]).values; i = rng.integers(0, len(g), (5000, len(g))); s = g[i].sum(1); v["差"] = (e - e0).mean(); r[n] = {a: round(float(x), 3) for a, x in v.items()}; r[n]["差の95%"] = [round(float(x), 3) for x in np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])]
    o[nm] = r; print(nm, r["地点"], r["工事"]); [print("  ", n, r[n]) for n in list(r)[2:]]
print("倍率", k); (H / "results/test.json").write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
