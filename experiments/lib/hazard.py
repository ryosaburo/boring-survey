"""離散時間の生存時間の分析による支持層の深さの推定（E57 で確かめた作りを部品にしたもの）。
fit_curve(c, F, tr, al, te, ...) → te の各地点の「深さ t まで支持層が出ていない確率」S（0〜H m、1 m 刻み）。
tr 届いた学習の地点（近い孔の値にも使う）、al 学習の行にする地点（届かなかった孔も入れてよい）。答え合わせの地点の z は使わない。"""
import numpy as np, lightgbm as lgb
from scipy.spatial.distance import cdist
from gbm2 import BASE
H = 60
PAR = dict(n_estimators=300, learning_rate=.03, num_leaves=15, min_child_samples=60, colsample_bytree=.5, subsample=.8, subsample_freq=1, reg_lambda=5, verbose=-1)


def expand(c, F, X, idx, pool, same_out):
    n = len(idx); d = cdist(c.xy[idx], c.xy[pool])
    if same_out: d[c.proj[idx][:, None] == c.proj[pool][None, :]] = np.inf
    o = np.argsort(d, 1, kind="stable")[:, :16]; w = 1 / np.maximum(np.take_along_axis(d, o, 1), .03); w /= w.sum(1, keepdims=True); zk = c.z[pool[o]]
    ref = [j for j, m in enumerate(F.names) if m in ("z1", "z2", "z3", "z_mean5", "idw16") or (m.startswith(("gs_", "gsh_")) and m.endswith("_depth"))]
    t = np.arange(H); A = np.repeat(X, H, 0); T = np.tile(t, n)[:, None]
    cdf = np.stack([(w * (zk <= u + 1)).sum(1) for u in t], 1).reshape(-1, 1); pdf = np.stack([(w * ((zk > u) & (zk <= u + 1))).sum(1) for u in t], 1).reshape(-1, 1)
    return np.hstack([A, T, T - A[:, ref], cdf, pdf]).astype(np.float32)


def fit_curve(c, F, tr, al, te, n_bag=2, par=None, save=None):
    assert c.reached[tr].all() and not set(c.proj[al]) & set(c.proj[te])
    E = expand(c, F, F.build(tr, al, True), al, tr, True); t = np.tile(np.arange(H), len(al)); z = np.repeat(c.z[al], H); r = np.repeat(c.reached[al], H)
    keep = np.where(r, t < z, t + 1 <= z); y = (r & (z > t) & (z <= t + 1)).astype(int)
    P = expand(c, F, F.build(tr, te, False), te, tr, False); h = 0
    for b in range(n_bag):
        m = lgb.LGBMClassifier(**{**PAR, **(par or {})}, random_state=b, n_jobs=BASE["n_jobs"]).fit(E[keep], y[keep]); h = h + m.predict_proba(P)[:, 1] / n_bag
        if save is not None: save.append(m)
    return np.hstack([np.ones((len(te), 1)), np.cumprod(1 - h.reshape(len(te), H), 1)])


def quant(S, p):
    """生存率が p になる深さ（p=0.5 が推定）。"""
    return np.array([np.interp(-p, -u, np.arange(S.shape[1])) for u in S])
