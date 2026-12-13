"""LightGBM で、位置と近くの地点の値（と足した特徴）から支持層の深さを推定する（E02 以降で使う）。
評価の定義（分け方・帯・成績・リークの数）は experiments/lib/common.py。

近くの地点から作る特徴（リークを避けるための作り方）:
  使ってよい地点（pool）は、その回の学習の組の、支持層に届いた地点だけ。
  学習の行  : pool のうち「自分と同じ工事」の地点を除いて作る（答え合わせの行では同じ工事の孔が pool に無いので、
              学習の行も同じ条件にそろえる）。
  答え合わせの行: pool からそのまま作る（同じ工事の孔は組の規則で pool に入らない。leak_stats で 0 を確かめる）。
  パラメータを選ぶ内側の交差検証でも、内側の学習の組を pool にして作り直す（内側の答え合わせの値を使わない）。
特徴（base）: x, y（km）、近い 5 地点の値と距離、近い 5 地点の値の平均と標準偏差、
              近い 16 地点の距離の逆数で重み付けした平均、500 m 以内の pool の地点数。
パラメータ: 内側の交差検証（学習の組の中を工事ごとに 4 つに分ける）の MAE が最小になる組を、
  num_leaves ∈ {7, 15, 31}、n_estimators ∈ {150, 400}、objective ∈ {l2, l1} から選ぶ。learning_rate 0.03、
  min_child_samples 20、subsample 0.8（bagging_freq 1）、colsample_bytree 0.8、乱数 0。
80% 区間: 同じパラメータで分位点（0.1 と 0.9）の回帰を別に学習する。
"""
import os
import warnings
from collections import defaultdict

import lightgbm as lgb
import numpy as np
from scipy.spatial.distance import cdist


warnings.filterwarnings("ignore")
K = 5
GRID = [(nl, ne, obj) for nl in (7, 15, 31) for ne in (150, 400) for obj in ("l2", "l1")]
BASE = dict(learning_rate=0.03, min_child_samples=20, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            random_state=0, verbose=-1, n_jobs=int(os.environ.get("GBM_JOBS", 8)))


def neigh_feats(xy, z, proj, pool, target, same_project_out):
    """target の行ごとに、pool の地点から近傍の特徴を作る。same_project_out=True なら同じ工事の地点を除く。"""
    d = cdist(xy[target], xy[pool])
    if same_project_out:
        d[proj[target][:, None] == proj[pool][None, :]] = np.inf
    idx = np.argsort(d, axis=1, kind="stable")
    dk = np.take_along_axis(d, idx[:, :16], axis=1)
    zk = z[pool][idx[:, :16]]
    w = 1.0 / np.maximum(dk, 1e-3)
    f = [xy[target]]
    f += [zk[:, :K], dk[:, :K]]
    f += [zk[:, :K].mean(1, keepdims=True), zk[:, :K].std(1, keepdims=True), ((w * zk).sum(1) / w.sum(1))[:, None],
          (d < 0.5).sum(1, keepdims=True)]
    return np.hstack(f)


def names():
    return ["x", "y"] + [f"z{i+1}" for i in range(K)] + [f"d{i+1}" for i in range(K)] + ["z_mean5", "z_std5", "idw16", "n_500m"]


def build(xy, z, proj, extra, pool, target, same_project_out):
    X = neigh_feats(xy, z, proj, pool, target, same_project_out)
    return np.hstack([X, extra[target]]) if extra is not None else X


def choose(xy, z, proj, extra, tr):
    """学習の組の中で、工事ごとに 4 つに分けた内側の交差検証でパラメータを選ぶ。"""
    projects = np.array(sorted(set(proj[tr])))
    rng = np.random.default_rng(0)
    inner = dict(zip(projects, rng.permutation(len(projects)) % 4))
    g = np.array([inner[p] for p in proj[tr]])
    tr_idx = np.where(tr)[0]
    err = defaultdict(list)
    for k in range(4):
        itr, ite = tr_idx[g != k], tr_idx[g == k]
        Xtr = build(xy, z, proj, extra, itr, itr, True)
        Xte = build(xy, z, proj, extra, itr, ite, False)
        for nl, ne, obj in GRID:
            m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, **BASE).fit(Xtr, z[itr])
            err[(nl, ne, obj)] += list(np.abs(m.predict(Xte) - z[ite]))
    return min(GRID, key=lambda p: np.mean(err[p]))


def gbm_model(extra=None, extra_names=(), target="depth", quantile=True):
    """runner.run に渡す LightGBM の推定。
    target="depth": 支持層の深さをそのまま学ぶ（E02・E03）。
    target="elev": 支持層の標高（孔口標高 − 深さ）を学び、推定の標高から深さに戻す。近くの地点の特徴も標高で作る。
    """
    def model(c, tr, te):
        y = c.z if target == "depth" else c.elev - c.z
        p = choose(c.xy, y, c.proj, extra, np.isin(np.arange(len(y)), tr))
        nl, ne, obj = p
        Xtr = build(c.xy, y, c.proj, extra, tr, tr, True)
        Xte = build(c.xy, y, c.proj, extra, tr, te, False)
        m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, **BASE).fit(Xtr, y[tr])
        pm = m.predict(Xte)
        if quantile:
            pl = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="quantile", alpha=0.1, **BASE).fit(Xtr, y[tr]).predict(Xte)
            ph = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="quantile", alpha=0.9, **BASE).fit(Xtr, y[tr]).predict(Xte)
        else:
            pl = ph = pm
        if target == "elev":
            pm, pl, ph = c.elev[te] - pm, c.elev[te] - ph, c.elev[te] - pl
        imp = dict(zip(names() + list(extra_names), map(float, m.booster_.feature_importance("gain"))))
        return {"pred": pm, "lo": pl, "hi": ph, "importance": imp, "params": p}
    return model


def load_extra(paths, rows):
    """特徴の CSV（site 列と特徴の列）を読み、rows の順の行列にする。空の値は NaN。"""
    import csv
    mats, cols = [], []
    for path in paths:
        tf = {r["site"]: r for r in csv.DictReader(open(path, encoding="utf-8"))}
        cs = [k for k in next(iter(tf.values())).keys() if k != "site"]
        mats.append(np.array([[float(tf[r["site"]][k]) if tf[r["site"]][k] not in ("", "nan") else np.nan for k in cs] for r in rows]))
        cols += cs
    return np.hstack(mats), cols
