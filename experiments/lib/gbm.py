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


def inner_groups(xy, proj, tr_idx, inner):
    """内側の交差検証の組（0〜3）。
    project: 工事ごとにランダムに 4 つ（E02〜E07）。
    spatial: 外側と同じ作り方（1 km ブロック＋同じ工事は最初の孔のブロック）で 4 つ（E08 から）。"""
    rng = np.random.default_rng(0)
    if inner == "project":
        projects = np.array(sorted(set(proj[tr_idx])))
        m = dict(zip(projects, rng.permutation(len(projects)) % 4))
        return np.array([m[p] for p in proj[tr_idx]])
    ox, oy = rng.uniform(0, 1, 2)
    keys = [(int(np.floor(xy[i, 0] + ox)), int(np.floor(xy[i, 1] + oy))) for i in tr_idx]
    blocks = sorted(set(keys))
    bm = dict(zip(blocks, rng.permutation(len(blocks)) % 4))
    first = {}
    for i, k in zip(tr_idx, keys):
        first.setdefault(proj[i], bm[k])
    return np.array([first[proj[i]] for i in tr_idx])


def choose(xy, z, proj, extra, tr, inner="project", oof=False, log_res=False):
    """学習の組の中の内側の交差検証でパラメータを選ぶ。
    oof=True なら、選んだパラメータでの内側の推定の残差（本当の値 − 推定）と、その地点から内側の学習の地点までの
    一番近い距離も返す（区間を作るため）。"""
    tr_idx = np.where(tr)[0]
    g = inner_groups(xy, proj, tr_idx, inner)
    err = defaultdict(list)
    res = defaultdict(list)
    dists, idx = [], []
    for k in range(4):
        itr, ite = tr_idx[g != k], tr_idx[g == k]
        if len(ite) == 0:
            continue
        Xtr = build(xy, z, proj, extra, itr, itr, True)
        Xte = build(xy, z, proj, extra, itr, ite, False)
        if oof:
            dists += list(cdist(xy[ite], xy[itr]).min(1))
            idx += list(ite)
        for nl, ne, obj in GRID:
            m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, **BASE).fit(Xtr, z[itr])
            pr = m.predict(Xte)
            err[(nl, ne, obj)] += list(np.abs(pr - z[ite]))
            if oof:
                res[(nl, ne, obj)] += list(np.log1p(np.maximum(z[ite], 0)) - np.log1p(np.maximum(pr, 0)) if log_res else z[ite] - pr)
    best = min(GRID, key=lambda p: np.mean(err[p]))
    if oof:
        choose.last_idx = np.array(idx)  # 内側の残差が、どの地点のものか（E10 で使う）
        return best, np.array(res[best]), np.array(dists)
    return best


def gbm_model(extra=None, extra_names=(), target="depth", quantile=True, inner="project", interval="quantile", resid_krige=False):
    """runner.run に渡す LightGBM の推定。
    target="depth": 支持層の深さをそのまま学ぶ（E02・E03）。
    target="elev": 支持層の標高（孔口標高 − 深さ）を学び、推定の標高から深さに戻す。近くの地点の特徴も標高で作る。
    """
    def model(c, tr, te):
        y = c.z if target == "depth" else c.elev - c.z
        mask = np.isin(np.arange(len(y)), tr)
        if interval in ("conformal", "conformal_log"):
            p, res, rd = choose(c.xy, y, c.proj, extra, mask, inner, oof=True, log_res=interval == "conformal_log")
        else:
            p = choose(c.xy, y, c.proj, extra, mask, inner)
        nl, ne, obj = p
        Xtr = build(c.xy, y, c.proj, extra, tr, tr, True)
        Xte = build(c.xy, y, c.proj, extra, tr, te, False)
        m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, **BASE).fit(Xtr, y[tr])
        pm = m.predict(Xte)
        if interval in ("conformal", "conformal_log"):
            # conformal_log では残差を log(1 + 深さ) の差で測り、幅が推定の深さに比例するようにする（E08）。
            # 内側の残差を、学習の地点までの距離の帯（0〜250 m、250 m〜1 km、1 km より遠い）ごとに分け、
            # 答え合わせの地点と同じ帯の残差の 10% 点と 90% 点を推定に足す（帯の残差が 30 個未満なら全部の残差）。
            dte = cdist(c.xy[te], c.xy[tr]).min(1)
            edges = [0, 0.25, 1.0, 1e9]
            pl, ph = np.empty(len(te)), np.empty(len(te))
            for a_, b_ in zip(edges[:-1], edges[1:]):
                r = res[(rd >= a_) & (rd < b_)]
                if len(r) < 30:
                    r = res
                q = np.quantile(r, [0.1, 0.9])
                sel = (dte >= a_) & (dte < b_)
                if interval == "conformal_log":
                    base = np.log1p(np.maximum(pm[sel], 0))
                    pl[sel], ph[sel] = np.expm1(base + q[0]), np.expm1(base + q[1])
                else:
                    pl[sel], ph[sel] = pm[sel] + q[0], pm[sel] + q[1]
        elif quantile:
            pl = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="quantile", alpha=0.1, **BASE).fit(Xtr, y[tr]).predict(Xte)
            ph = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="quantile", alpha=0.9, **BASE).fit(Xtr, y[tr]).predict(Xte)
        else:
            pl = ph = pm
        if resid_krige:
            # 内側の残差（log でない場合）をクリギングで補間し、推定と区間に足す（E10）
            from baselines import Kriging
            ridx = choose.last_idx
            k = Kriging().fit(c.xy[ridx], res, c.proj[ridx])
            adj = k.predict(c.xy[te])[0]
            pm, pl, ph = pm + adj, pl + adj, ph + adj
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
