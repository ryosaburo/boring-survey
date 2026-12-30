"""TabPFN と深さごとの確率（p2）の平均の推定に付ける 80% 幅を決める。
作り: 2 つの分布の 10%・50%・90% 点を平均し、上下の幅を倍率 a で伸ばす。a は答え合わせの組以外の地点（同じ乱数の別の組の、外した推定）だけで決める。
p2 の 80% 幅は狭すぎる（62〜69%）ので、平均の前に使わず、TabPFN だけの幅を使う版も比べる。→ results/interval.json"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib")); from common import PRED_DIR  # noqa: E402
rd = lambda p, t, S: pd.concat([pd.read_csv(PRED_DIR / f"{p}{t}_{s}.csv") for s in S]).query("reached==1").set_index(["seed", "site"])
o = {"定義": __doc__}
for nm, t, S in (("0〜4", "", range(5)), ("5〜12", "", range(5, 13)), ("区", "_ward", [0])):
    T, H = rd("E56/depth", t, S), rd("E58/p2", t, S).reindex(rd("E56/depth", t, S).index); z = T.z.values; f = T.fold.values; sd = T.index.get_level_values("seed").values
    mid = (T.pred + H.pred).values / 2; r = {}
    for v, dn, up in (("平均の幅", ((T.pred - T.lo) + (H.pred - H.lo)).values / 2, ((T.hi - T.pred) + (H.hi - H.pred)).values / 2), ("TabPFN の幅", (T.pred - T.lo).values, (T.hi - T.pred).values)):
        dn, up = np.maximum(dn, .5), np.maximum(up, .5); sc = np.where(z < mid, (mid - z) / dn, (z - mid) / up); a = np.ones(len(z))
        for s in S:
            for k in np.unique(f[sd == s]): te = (sd == s) & (f == k); a[te] = np.quantile(sc[(sd == s) & (f != k)], .8)
        for w, m in (("そのまま", 1), ("倍率つき", a)):
            lo, hi = np.maximum(mid - m * dn, 0), mid + m * up; ok = (z >= lo) & (z <= hi); q = mid <= 12
            r[v + "・" + w] = {"入った割合": round(ok.mean(), 3), "推定12m以下": round(ok[q].mean(), 3), "12m超": round(ok[~q].mean(), 3), "幅の中央値": round(float(np.median(hi - lo)), 1), "倍率の中央値": round(float(np.median(a)) if w == "倍率つき" else 1, 2)}
    o[nm] = r; print(nm); [print("  ", k, v) for k, v in r.items()]
(Path(__file__).parent / "results/interval.json").write_text(json.dumps(o, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
