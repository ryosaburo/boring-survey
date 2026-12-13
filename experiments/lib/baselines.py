"""地図のデータを使わない基準の方法（E01 で使い、のちの実験の基準にもする）。
評価の定義は experiments/lib/common.py。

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
import numpy as np
from scipy.optimize import curve_fit
from scipy.spatial.distance import cdist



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


def as_model(method):
    """runner.run に渡す形にする。"""
    def model(c, tr, te):
        m = METHODS[method]().fit(c.xy[tr], c.z[tr], c.proj[tr])
        p, lo, hi = m.predict(c.xy[te])
        out = {"pred": p, "lo": lo, "hi": hi}
        if method == "idw":
            out["params"] = (int(m.k), int(m.p))
        return out
    return model
