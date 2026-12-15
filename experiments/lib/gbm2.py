"""第 2 期（E13〜）の LightGBM。gbm.py（E02〜E11）と同じ作りに、近くの地点の特徴の追加と学び方の切り替えを足した。
追加を何も指定しないときは、gbm.gbm_model(extra, cols, inner="spatial", interval="conformal_log") と同じ推定になる
（E13/same_as_e11 で確かめる）。

近くの地点の特徴の決まり（gbm.py と同じ）:
  pool = その回の学習の組の、支持層に届いた地点。学習の行では同じ工事の地点を pool から除いて作る。
  答え合わせの地点の値（深さ・N 値・層）はどの形でも使わない。aux の表の値は pool の地点のものだけを使う。
追加の特徴（groups に名前を入れる）:
  elevadj  近い地点の支持層の標高を自分の地点に引き継いだ深さ = 近い地点の深さ + (自分の 5 m 標高 − 近い地点の 5 m 標高)。
           近い 5 地点の値、その平均、近い 16 地点の距離の逆数の重み付き平均、一番近い地点との標高の差。
  dir      近い 3 地点への向き（東西・南北の差、km）。
  samelf   自分と同じ地形の分類（自然地形）の pool の地点で一番近いものの深さと距離、近い 5 地点のうち同じ分類の数。
  nthr     近い 5 地点の「N 値 30 以上・20 以上が初めて出た深さ」の一番近いものの値と平均（spt_depths.csv）。
  cens     学習の組の「届かなかった地点」（深さは下限）で一番近いものの下限と距離、500 m 以内の数。
           内側の交差検証では、届かなかった地点も内側の組に入れ（同じブロック・同じ工事の規則）、内側の答え合わせの組のものは使わない。
  soft     近い地点の「支持層のすぐ下に N 値 30 未満の層がある」（spt_depths.csv の soft_below50）の、一番近いもの・5 地点の平均・
           16 地点の距離の逆数の重み付き平均（E12 で、この地点の誤差が大きかったため）
  c3       近い地点の「N 値 50 以上が下 3 m も続く最初の深さ」（n50c3_depth）の、一番近いもの・5 地点の平均・16 地点の重み付き平均
届かなかった地点の行（E18、cens_rows）:
  None     使わない（gbm.py と同じ）
  "lb"     学習の組の届かなかった地点を、目的の値 = 下限（掘った深さ）として学習の行に足す
  "lb_w"   同じだが、重みを 0.5 にする
合わせる（E20、ens）:
  ("rf", "krig") など。内側の交差検証の外した組の推定で、LightGBM と相手の推定を合わせる重み（和 1、0.1 刻み）を MAE が最小に
  なるように選び、区間の残差も合わせた推定で測る。
学び方（E15）:
  target   "depth"（そのまま）/ "log"（log(1 + 深さ) を学んで戻す）/ "sqrt"
  grid     "base"（gbm.py の 12 通り）/ "wide"（学習率・葉の最小の数・列の割合も探す）
  bag      乱数を変えた木の数（推定は平均）。1 なら gbm.py と同じ
"""
import os
import warnings
from collections import defaultdict

import lightgbm as lgb
import numpy as np
from scipy.spatial.distance import cdist

warnings.filterwarnings("ignore")
K = 5
GRID_BASE = [(nl, ne, obj, 0.03, 20, 0.8) for nl in (7, 15, 31) for ne in (150, 400) for obj in ("l2", "l1")]
GRID_WIDE = [(nl, ne, obj, lr, mcs, 0.8) for nl in (7, 15, 31) for ne, lr in ((400, 0.03), (1200, 0.01)) for obj in ("l1", "huber")
             for mcs in (10, 40)]
BASE = dict(subsample=0.8, subsample_freq=1, random_state=0, verbose=-1, n_jobs=int(os.environ.get("GBM_JOBS", 8)))


def fwd(y, target):
    return {"depth": y, "log": np.log1p(np.maximum(y, 0)), "sqrt": np.sqrt(np.maximum(y, 0))}[target]


def inv(y, target):
    return {"depth": y, "log": np.expm1(y), "sqrt": np.maximum(y, 0) ** 2}[target]


class Feats:
    """近くの地点の特徴を作る。c は runner.Ctx、extra は地点ごとの特徴の行列（地形・層）、aux は追加の表。"""

    def __init__(self, c, extra, extra_names, groups, aux, k=K):
        self.c, self.extra, self.groups, self.aux, self.k = c, extra, set(groups), aux, k
        self.names = ["x", "y"] + [f"z{i+1}" for i in range(k)] + [f"d{i+1}" for i in range(k)] + ["z_mean5", "z_std5", "idw16", "n_500m"]
        if "elevadj" in self.groups:
            self.names += [f"adj{i+1}" for i in range(K)] + ["adj_mean5", "adj_idw16", "ddem1"]
        if "dir" in self.groups:
            self.names += [f"{a}{i+1}" for i in range(3) for a in ("dx", "dy")]
        if "samelf" in self.groups:
            self.names += ["z_samelf", "d_samelf", "n_samelf5"]
        if "nthr" in self.groups:
            self.names += ["n30_1", "n30_mean5", "n20_1", "n20_mean5"]
        if "cens" in self.groups:
            self.names += ["cens_lb1", "cens_d1", "cens_n500"]
        if "soft" in self.groups:
            self.names += ["soft_1", "soft_mean5", "soft_idw16"]
        if "c3" in self.groups:
            self.names += ["c3_1", "c3_mean5", "c3_idw16"]
        if "rot" in self.groups:
            self.names += [f"rot{a}" for a in ROT]
        self.names += list(extra_names)

    def build(self, pool, target, same_out, cens=None):
        c, xy, z, proj = self.c, self.c.xy, self.c.z, self.c.proj
        d = cdist(xy[target], xy[pool])
        if same_out:
            d[proj[target][:, None] == proj[pool][None, :]] = np.inf
        idx = np.argsort(d, axis=1, kind="stable")
        dk = np.take_along_axis(d, idx[:, :16], axis=1)
        pk = pool[idx[:, :16]]
        zk = z[pk]
        w = 1.0 / np.maximum(dk, 1e-3)
        kk = self.k  # 近い孔の値と距離を何本まで並べるか（既定 5。E27 で 3・8）。平均と標準偏差も同じ本数で
        f = [xy[target], zk[:, :kk], dk[:, :kk], zk[:, :kk].mean(1, keepdims=True), zk[:, :kk].std(1, keepdims=True),
             ((w * zk).sum(1) / w.sum(1))[:, None], (d < 0.5).sum(1, keepdims=True)]
        if "elevadj" in self.groups:
            dem = self.aux["dem"]
            adj = zk + (dem[target][:, None] - dem[pk])
            f += [adj[:, :K], adj[:, :K].mean(1, keepdims=True), ((w * adj).sum(1) / w.sum(1))[:, None], (dem[target] - dem[pk[:, 0]])[:, None]]
        if "dir" in self.groups:
            f += [np.stack([xy[target, 0] - xy[pk[:, i], 0], xy[target, 1] - xy[pk[:, i], 1]], 1) for i in range(3)]
        if "samelf" in self.groups:
            lf = self.aux["lf"]
            ds = np.where(lf[target][:, None] == lf[pool][None, :], d, np.inf)
            j = ds.argmin(1)
            dmin = ds[np.arange(len(target)), j]
            ok = np.isfinite(dmin)
            f += [np.where(ok, z[pool[j]], np.nan)[:, None], np.where(ok, dmin, np.nan)[:, None], (lf[pk[:, :K]] == lf[target][:, None]).sum(1, keepdims=True)]
        if "nthr" in self.groups:
            n30, n20 = self.aux["n30"], self.aux["n20"]
            f += [n30[pk[:, 0]][:, None], np.nanmean(n30[pk[:, :K]], 1, keepdims=True), n20[pk[:, 0]][:, None], np.nanmean(n20[pk[:, :K]], 1, keepdims=True)]
        if "cens" in self.groups:
            if cens is None or len(cens) == 0:
                f += [np.full((len(target), 3), np.nan)]
            else:
                dc = cdist(xy[target], xy[cens])
                if same_out:
                    dc[proj[target][:, None] == proj[cens][None, :]] = np.inf
                j = dc.argmin(1)
                dm = dc[np.arange(len(target)), j]
                ok = np.isfinite(dm)
                f += [np.where(ok, z[cens[j]], np.nan)[:, None], np.where(ok, dm, np.nan)[:, None], (dc < 0.5).sum(1, keepdims=True)]
        if "soft" in self.groups:
            sb = self.aux["soft"][pk]
            f += [sb[:, :1], np.nanmean(sb[:, :K], 1, keepdims=True), (np.nansum(w * sb, 1) / w.sum(1))[:, None]]
        if "c3" in self.groups:
            c3 = self.aux["c3"][pk]
            ww = np.where(np.isnan(c3), 0, w)
            f += [c3[:, :1], np.nanmean(c3[:, :K], 1, keepdims=True), (np.nansum(ww * np.nan_to_num(c3), 1) / np.maximum(ww.sum(1), 1e-9))[:, None]]
        if "rot" in self.groups:
            # 座標を回した軸（木は x・y に平行にしか分けられないので、斜めの境目を学びやすくする。E25）
            f += [(xy[target, 0] * np.cos(np.radians(a)) + xy[target, 1] * np.sin(np.radians(a)))[:, None] for a in ROT]
        X = np.hstack([np.asarray(a, float) for a in f])
        return np.hstack([X, self.extra[target]]) if self.extra is not None else X


def inner_groups(xy, proj, tr_idx, other_idx=()):
    """内側の交差検証の組（0〜3）。gbm.inner_groups(inner="spatial") と同じ乱数の使い方で tr_idx の組を決める。
    other_idx（届かなかった地点）は、同じ工事があればその組、無ければ自分のブロックの組、どちらも無ければ -1（いつも pool 側）。"""
    rng = np.random.default_rng(0)
    ox, oy = rng.uniform(0, 1, 2)
    key = lambda i: (int(np.floor(xy[i, 0] + ox)), int(np.floor(xy[i, 1] + oy)))  # noqa: E731
    keys = [key(i) for i in tr_idx]
    blocks = sorted(set(keys))
    bm = dict(zip(blocks, rng.permutation(len(blocks)) % 4))
    first = {}
    for i, k in zip(tr_idx, keys):
        first.setdefault(proj[i], bm[k])
    g = np.array([first[proj[i]] for i in tr_idx])
    go = np.array([first.get(proj[i], bm.get(key(i), -1)) for i in other_idx], dtype=int)
    return g, go


def fit_predict(params, Xtr, ytr, Xte, bag, w=None):
    nl, ne, obj, lr, mcs, cs = params
    out = np.zeros(len(Xte))
    for b in range(bag):
        kw = dict(BASE, random_state=b)
        m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, learning_rate=lr, min_child_samples=mcs, colsample_bytree=cs, **kw).fit(Xtr, ytr, sample_weight=w)
        out += m.predict(Xte) / bag
    return out, m


def simplex(n, step=0.1):
    """和が 1 の重みの組（step 刻み）。"""
    import itertools
    m = int(round(1 / step))
    return [tuple(x / m for x in t) for t in itertools.product(range(m + 1), repeat=n) if sum(t) == m]


ROT = (15, 30, 45, 60, 75, 105, 120, 135, 150, 165)


def proj_weight(proj, idx, kind):
    """学習の行の重み（E26）。sqrt: 1/√(学習の組の中の同じ工事の孔の数)、inv: 1/(同じ数)。平均が 1 になるようにそろえる。"""
    if kind is None:
        return None
    from collections import Counter
    n = Counter(proj[idx])
    w = np.array([1 / np.sqrt(n[p]) if kind == "sqrt" else 1 / n[p] for p in proj[idx]])
    return w / w.mean()


def gbm2_model(extra=None, extra_names=(), groups=(), aux=None, target="depth", grid="base", bag=1, cens_rows=None, ens=(), pw=None,
               k_neigh=K, offset=None, pbag=0, pfrac=0.8):
    """runner.run に渡す推定。区間は gbm.py の conformal_log と同じ（内側の残差を log(1 + 深さ) で測り、距離の帯ごとの 10%・90% 点）。"""
    G = GRID_BASE if grid == "base" else GRID_WIDE

    def model(c, tr, te):
        F = Feats(c, extra, extra_names, groups, aux or {}, k_neigh)
        # offset: 特徴の列（例 idw16）からのずれを学び、推定にその列を足して戻す（E28）。深さのまま学ぶときだけ
        assert offset is None or (target == "depth" and cens_rows is None and not ens)
        jo = F.names.index(offset) if offset else None
        need_cens = "cens" in F.groups or cens_rows is not None
        cens_all = np.array([i for i in getattr(c, "train_all", []) if not c.reached[i]], dtype=int) if need_cens else np.array([], int)
        yt = fwd(c.z, target)
        # 内側の交差検証でパラメータを選び、選んだパラメータの内側の残差（log）を集める
        g, gc = inner_groups(c.xy, c.proj, tr, cens_all)
        err, res, oof = defaultdict(list), defaultdict(list), defaultdict(list)
        rd, zs = [], []
        oof_o = {e: [] for e in ens}
        for k in range(4):
            itr, ite = tr[g != k], tr[g == k]
            if len(ite) == 0:
                continue
            ic = cens_all[gc != k] if need_cens else None
            Xtr = F.build(itr, itr, True, ic)
            Xte = F.build(itr, ite, False, ic)
            rd += list(cdist(c.xy[ite], c.xy[itr]).min(1))
            wi = proj_weight(c.proj, itr, pw)
            otr, ote = (Xtr[:, jo], Xte[:, jo]) if offset else (0, 0)
            for p in G:
                pr = inv(fit_predict(p, Xtr, yt[itr] - otr, Xte, 1, wi)[0] + ote, target)
                err[p] += list(np.abs(pr - c.z[ite]))
                res[p] += list(np.log1p(np.maximum(c.z[ite], 0)) - np.log1p(np.maximum(pr, 0)))
                if ens:
                    oof[p] += list(pr)
            for e in ens:
                oof_o[e] += list(other_predict(e, c, itr, ite, Xtr, Xte, yt, target))
            zs += list(c.z[ite])
        best = min(G, key=lambda p: np.mean(err[p]))
        wts = None
        if ens:
            # 内側の推定（外した組）を合わせる重みを、MAE が最小になるように 0.1 刻みで選ぶ
            P = np.array([oof[best]] + [oof_o[e] for e in ens])
            zs_ = np.array(zs)
            wts = min(simplex(len(P)), key=lambda w: np.mean(np.abs(np.array(w) @ P - zs_)))
            comb = np.array(wts) @ P
            res[best] = list(np.log1p(np.maximum(zs_, 0)) - np.log1p(np.maximum(comb, 0)))
        res, rd = np.array(res[best]), np.array(rd)
        Xtr = F.build(tr, tr, True, cens_all if need_cens else None)
        Xte = F.build(tr, te, False, cens_all if need_cens else None)
        wtr = None
        if cens_rows is not None and len(cens_all):
            # 届かなかった地点の行：特徴は学習の行と同じ作り方（pool は届いた地点、同じ工事を除く）、目的の値は下限
            Xc = F.build(tr, cens_all, True, cens_all)
            Xtr = np.vstack([Xtr, Xc])
            ytr_all = np.concatenate([yt[tr], yt[cens_all]])
            wtr = np.concatenate([np.ones(len(tr)), np.full(len(cens_all), 0.5 if cens_rows == "lb_w" else 1.0)])
        else:
            ytr_all = yt[tr]
            wtr = proj_weight(c.proj, tr, pw)
        if pbag:
            # 工事を pfrac ずつ抜き出して pbag 個のモデルを学習し、推定を平均する（E31）。特徴（近くの地点の pool）は tr 全体で作ったまま
            assert not offset and cens_rows is None and wtr is None
            up = np.unique(c.proj[tr])
            praw = np.zeros(len(te))
            for b in range(pbag):
                keep = set(np.random.default_rng(1000 + b).choice(up, max(1, int(round(pfrac * len(up)))), replace=False))
                sel = np.array([c.proj[i] in keep for i in tr])
                pb, m = fit_predict(best, Xtr[sel], ytr_all[sel], Xte, 1)
                praw += pb / pbag
        elif offset:
            praw, m = fit_predict(best, Xtr, ytr_all - Xtr[:, jo], Xte, bag, wtr)
            praw = praw + Xte[:, jo]
        else:
            praw, m = fit_predict(best, Xtr, ytr_all, Xte, bag, wtr)
        pm = inv(praw, target)
        if ens:
            pm = wts[0] * pm + sum(w * other_predict(e, c, tr, te, Xtr[:len(tr)], Xte, yt, target) for w, e in zip(wts[1:], ens) if w > 0)
        dte = cdist(c.xy[te], c.xy[tr]).min(1)
        pl, ph = np.empty(len(te)), np.empty(len(te))
        for a_, b_ in zip([0, 0.25, 1.0], [0.25, 1.0, 1e9]):
            r = res[(rd >= a_) & (rd < b_)]
            if len(r) < 30:
                r = res
            q = np.quantile(r, [0.1, 0.9])
            sel = (dte >= a_) & (dte < b_)
            base = np.log1p(np.maximum(pm[sel], 0))
            pl[sel], ph[sel] = np.expm1(base + q[0]), np.expm1(base + q[1])
        imp = dict(zip(F.names, map(float, m.booster_.feature_importance("gain"))))
        return {"pred": pm, "lo": pl, "hi": ph, "importance": imp, "params": best if not ens else (best, tuple(wts))}
    return model


def other_predict(e, c, itr, ite, Xtr, Xte, yt, target):
    """合わせる相手のモデルの推定（深さ）。rf: ランダムフォレスト（同じ特徴）、krig: クリギング（位置と深さだけ）。"""
    if e == "rf":
        from sklearn.ensemble import RandomForestRegressor
        m = RandomForestRegressor(n_estimators=300, min_samples_leaf=3, max_features=0.5, random_state=0, n_jobs=BASE["n_jobs"]).fit(Xtr, yt[itr])
        return inv(m.predict(Xte), target)
    if e == "krig":
        from baselines import Kriging
        return Kriging().fit(c.xy[itr], c.z[itr], c.proj[itr]).predict(c.xy[ite])[0]
    raise ValueError(e)


def load_aux(rows):
    """追加の特徴に使う地点ごとの値（rows の順）。dem: 5 m 標高（無ければ孔口標高）、lf: 地形の分類の番号、n30・n20: spt_depths.csv。"""
    import csv
    from common import D
    T = {r["site"]: r for r in csv.DictReader((D / "terrain_features.csv").open(encoding="utf-8"))}
    S = {r["site"]: r for r in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
    lfs = sorted({k for r in T.values() for k in r if k.startswith("lf_")})
    dem = np.array([float(r["dem_m"]) if r["dem_m"] != "" else float(r["elev_m"]) for r in rows])
    lf = np.array([next((j for j, k in enumerate(lfs) if T.get(r["site"], {}).get(k) == "1"), -1) for r in rows])
    num = lambda s, k: float(S[s][k]) if s in S and S[s][k] != "" else np.nan  # noqa: E731
    return {"dem": dem, "lf": lf, "n30": np.array([num(r["site"], "n30_depth") for r in rows]),
            "n20": np.array([num(r["site"], "n20_depth") for r in rows]),
            "soft": np.array([num(r["site"], "soft_below50") for r in rows]),
            "c3": np.array([num(r["site"], "n50c3_depth") for r in rows])}
