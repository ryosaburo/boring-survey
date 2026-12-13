"""実験 1：地図のデータを使わない基準の方法で、支持層の深さを推定する。

使い方: python3 scripts/exp1_baselines.py   （先に scripts/build_dataset.py）
出力:   data/derived/exp1_results.json（方法 × 分け方 × 帯の成績。繰り返し 5 回の平均と標準偏差）
        data/derived/exp1_preds.csv（地点ごとの推定。分け方・繰り返し・方法ごと）
評価の定義は scripts/exp_common.py。

方法:
  median   学習の地点の中央値をどこでも返す。
  nearest  一番近い学習の地点の値。
  idw      近い k 地点を、距離の p 乗の逆数で重み付けして平均する。k ∈ {4, 8, 16, 32}、p ∈ {1, 2, 3} を、
           学習の地点の中だけで、1 工事ずつ抜いて推定した MAE が最小になる組で決める
           （1 点抜きにすると同じ工事の隣の孔が残り、近くだけを見る組が選ばれ、区間も狭くなるため）。
  kriging  通常クリギング。指数型のバリオグラム（ナゲット・シル・レンジ）を、学習の地点の経験バリオグラム
           （0.25 km 刻み、5 km まで）に、組の数で重み付けした最小二乗で当てはめる。学習の地点すべてを使う。
80% 区間:
  median・nearest・idw  学習の地点の、1 工事ずつ抜いた残差の 10% 点と 90% 点を、推定に足す。
  kriging               推定 ± 1.2816 × クリギングの標準偏差。
"""
import csv
import json
from collections import defaultdict

import numpy as np
from scipy.optimize import curve_fit
from scipy.spatial.distance import cdist

from exp_common import D, N_FOLD, N_REP, band_of, folds, leak_stats, load, summarize


def idw_predict(dist, ztr, k, p):
    idx = np.argsort(dist, axis=1, kind="stable")[:, :k]  # 同じ距離の地点は表の順で選ぶ（版で結果が変わらないように）
    d = np.take_along_axis(dist, idx, axis=1)
    w = 1.0 / np.maximum(d, 1e-3) ** p
    return (w * ztr[idx]).sum(1) / w.sum(1)


def lopo_dist(xy, groups):
    """同じ工事どうしの距離を無限大にした距離行列（1 工事ずつ抜く推定に使う）。"""
    d = cdist(xy, xy)
    d[groups[:, None] == groups[None, :]] = np.inf
    return d


class Median:
    def fit(self, xy, z, groups):
        self.m = float(np.median(z))
        res = z - self.m
        self.q = np.quantile(res, [0.1, 0.9])
        return self

    def predict(self, xy):
        p = np.full(len(xy), self.m)
        return p, p + self.q[0], p + self.q[1]


class IDW:
    def __init__(self, fixed=None):
        self.fixed = fixed  # (k, p)。None なら LOO で選ぶ

    def fit(self, xy, z, groups):
        self.xy, self.z = xy, z
        d = lopo_dist(xy, groups)
        grid = [self.fixed] if self.fixed else [(k, p) for k in (4, 8, 16, 32) for p in (1, 2, 3)]
        best = min(grid, key=lambda kp: np.mean(np.abs(idw_predict(d, z, *kp) - z)))
        self.k, self.p = best
        self.q = np.quantile(z - idw_predict(d, z, *best), [0.1, 0.9])
        return self

    def predict(self, xy):
        p = idw_predict(cdist(xy, self.xy), self.z, self.k, self.p)
        return p, p + self.q[0], p + self.q[1]


def expvar(h, nug, sill, rng):
    return nug + sill * (1 - np.exp(-h / rng))


class Kriging:
    def fit(self, xy, z, groups):
        self.xy, self.z = xy, z
        d = cdist(xy, xy)
        g = 0.5 * (z[:, None] - z[None, :]) ** 2
        iu = np.triu_indices(len(z), 1)
        dh, gh = d[iu], g[iu]
        edges = np.arange(0, 5.0001, 0.25)
        hs, gs, ns = [], [], []
        for a, b in zip(edges[:-1], edges[1:]):
            m = (dh >= a) & (dh < b)
            if m.sum() >= 10:
                hs.append(dh[m].mean()); gs.append(gh[m].mean()); ns.append(m.sum())
        hs, gs, ns = map(np.array, (hs, gs, ns))
        v = float(np.var(z))
        self.par, _ = curve_fit(expvar, hs, gs, p0=[0.3 * v, 0.7 * v, 1.0], sigma=1 / np.sqrt(ns),
                                bounds=([0, 1e-6, 0.01], [5 * v, 5 * v, 20]), maxfev=20000)
        n = len(z)
        A = np.ones((n + 1, n + 1))
        A[:n, :n] = expvar(d, *self.par)
        np.fill_diagonal(A[:n, :n], 0.0)
        A[n, n] = 0.0
        self.Ainv = np.linalg.pinv(A)
        return self

    def predict(self, xy):
        n = len(self.z)
        b = np.ones((n + 1, len(xy)))
        b[:n] = expvar(cdist(self.xy, xy), *self.par)
        w = self.Ainv @ b
        p = w[:n].T @ self.z
        var = np.maximum((w * b).sum(0), 0)
        s = np.sqrt(var)
        return p, p - 1.2816 * s, p + 1.2816 * s


METHODS = {"median": lambda: Median(), "nearest": lambda: IDW((1, 1)), "idw": lambda: IDW(), "kriging": lambda: Kriging()}
NAMES = {"median": "全体の中央値", "nearest": "最寄りの地点", "idw": "距離の重み付き平均", "kriging": "クリギング"}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default="all", choices=["all", "city"],
                    help="city: 周りの市町の地点を学習に使わない（組の割り当ては同じ。足した地点の効果を同じ組で比べるため）")
    a = ap.parse_args()
    suffix = "" if a.train == "all" else "_citytrain"
    rows = load()
    xy = np.array([[r["x"], r["y"]] for r in rows])
    z = np.array([r["z"] for r in rows])
    reached = np.array([r["reached"] for r in rows])
    proj = np.array([r["project"] for r in rows])
    in_city = np.array([r["in_city"] for r in rows])
    leaks = defaultdict(lambda: {"n_test": 0, "same_project": 0, "within_50m": 0})
    results = defaultdict(lambda: defaultdict(list))
    params = defaultdict(list)
    pred_rows = []
    for kind in ("spatial", "spatial_point", "random"):
        for seed in range(N_REP):
            f = folds(rows, kind, seed)
            per = defaultdict(list)
            for k in range(N_FOLD):
                tr = (f != k) & reached & (in_city if a.train == "city" else True)
                te = (f == k) & in_city
                for key, v in leak_stats(rows, f, k, tr).items():
                    leaks[kind][key] += v
                dmin = cdist(xy[te], xy[tr]).min(1)
                for mname, make in METHODS.items():
                    m = make().fit(xy[tr], z[tr], proj[tr])
                    if mname == "idw":
                        params["idw (k, p)"].append([int(m.k), int(m.p)])
                    if mname == "kriging":
                        params["kriging (nugget, sill, range_km)"].append([round(float(x), 3) for x in m.par])
                    p, lo, hi = m.predict(xy[te])
                    for j, i in enumerate(np.where(te)[0]):
                        q = {"z": z[i], "pred": float(p[j]), "lo": float(lo[j]), "hi": float(hi[j]),
                             "reached": bool(reached[i]), "band": band_of(dmin[j])}
                        per[mname].append(q)
                        pred_rows.append({"kind": kind, "seed": seed, "method": mname, "site": rows[i]["site"],
                                          "z": z[i], "reached": int(reached[i]), "pred": round(q["pred"], 3),
                                          "lo": round(q["lo"], 3), "hi": round(q["hi"], 3), "dmin_km": round(float(dmin[j]), 4)})
            for mname, preds in per.items():
                results[(kind, mname)][seed] = summarize(preds)
    out = {"定義": __doc__.strip(), "学習に使う地点": a.train,
           "地点": {"使う": len(rows), "うち福岡市内": int(in_city.sum()), "届いた": int(reached.sum()), "届かなかった": int((~reached).sum()),
                   "答え合わせ（福岡市内・届いた）": int((in_city & reached).sum())},
           "リークの数（5 回 × 5 組の合計）": {k: dict(v) for k, v in leaks.items()},
           "成績": {}, "選んだパラメータ": {k: v for k, v in params.items()}}
    for (kind, mname), by_seed in results.items():
        seeds = list(by_seed.values())
        agg = {}
        for band in seeds[0]:
            agg[band] = {}
            for metric in seeds[0][band]:
                vals = [s[band][metric] for s in seeds if s[band][metric] is not None]
                agg[band][metric] = {"平均": round(float(np.mean(vals)), 3), "標準偏差": round(float(np.std(vals)), 3)} if vals else None
        out["成績"].setdefault(kind, {})[NAMES[mname]] = agg
    (D / f"exp1{suffix}_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    with (D / f"exp1{suffix}_preds.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(pred_rows[0].keys()))
        w.writeheader()
        w.writerows(pred_rows)
    print("リーク", json.dumps(out["リークの数（5 回 × 5 組の合計）"], ensure_ascii=False))
    for kind in ("spatial", "spatial_point", "random"):
        print("==", kind)
        for mname, agg in out["成績"][kind].items():
            print(f"{mname:12s}", "  ".join(f"{b}:{agg[b]['MAE']['平均']:.2f}±{agg[b]['MAE']['標準偏差']:.2f}(n≈{agg[b]['答え合わせの数（届いた）']['平均']:.0f})" for b in agg),
                  "cov80", agg["全体"]["80% 区間に入った割合"]["平均"], "浅", agg["全体"]["届かなかった地点で下限より浅い割合"]["平均"])


if __name__ == "__main__":
    main()
