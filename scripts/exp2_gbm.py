"""実験 2：勾配ブースティング（LightGBM）で、位置と近くの地点の値から支持層の深さを推定する。

使い方: uv run python scripts/exp2_gbm.py [--features base|terrain]   （先に scripts/build_dataset.py）
出力:   data/derived/exp2_<features>_results.json、exp2_<features>_preds.csv
評価の定義（分け方・帯・成績・リークの数）は scripts/exp_common.py。クリギングと同じ組で比べる。

近くの地点から作る特徴（リークを避けるための作り方）:
  使ってよい地点（pool）は、その回の学習の組の、支持層に届いた地点だけ。
  学習の行  : pool のうち「自分と同じ工事」の地点を除いて作る（答え合わせの行では同じ工事の孔が pool に無いので、
              学習の行も同じ条件にそろえる）。
  答え合わせの行: pool からそのまま作る（同じ工事の孔は組の規則で pool に入らない。leak_stats で 0 を確かめる）。
  パラメータを選ぶ内側の交差検証でも、内側の学習の組を pool にして作り直す（内側の答え合わせの値を使わない）。
特徴（base）: x, y（km）、近い 5 地点の深さと距離、近い 5 地点の深さの平均と標準偏差、
              近い 16 地点の距離の逆数で重み付けした平均、500 m 以内の pool の地点数。
特徴（terrain）: base に scripts/make_terrain_features.py の地形の特徴を足す（実験 3）。
パラメータ: 内側の交差検証（学習の組の中を工事ごとに 4 つに分ける）の MAE が最小になる組を、
  num_leaves ∈ {7, 15, 31}、n_estimators ∈ {150, 400}、objective ∈ {l2, l1} から選ぶ。learning_rate 0.03、
  min_child_samples 20、subsample 0.8（bagging_freq 1）、colsample_bytree 0.8、乱数 0。
80% 区間: 同じパラメータで分位点（0.1 と 0.9）の回帰を別に学習する。
"""
import argparse
import csv
import json
import warnings
from collections import defaultdict

import lightgbm as lgb
import numpy as np
from scipy.spatial.distance import cdist

from exp_common import D, N_FOLD, N_REP, band_of, folds, leak_stats, load, summarize

warnings.filterwarnings("ignore")
K = 5
GRID = [(nl, ne, obj) for nl in (7, 15, 31) for ne in (150, 400) for obj in ("l2", "l1")]
BASE = dict(learning_rate=0.03, min_child_samples=20, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            random_state=0, verbose=-1, n_jobs=8)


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default="base", choices=["base", "terrain"])
    ap.add_argument("--kinds", default="spatial,random")
    ap.add_argument("--train", default="all", choices=["all", "city"],
                    help="city: 周りの市町の地点を学習と近傍の特徴に使わない（組の割り当ては同じ）")
    a = ap.parse_args()
    rows = load()
    xy = np.array([[r["x"], r["y"]] for r in rows])
    z = np.array([r["z"] for r in rows])
    reached = np.array([r["reached"] for r in rows])
    in_city = np.array([r["in_city"] for r in rows])
    proj = np.array([r["project"] for r in rows])
    extra, extra_names = None, []
    if a.features == "terrain":
        tf = {r["site"]: r for r in csv.DictReader((D / "terrain_features.csv").open(encoding="utf-8"))}
        extra_names = [c for c in next(iter(tf.values())).keys() if c != "site"]
        extra = np.array([[float(tf[r["site"]][c]) if tf[r["site"]][c] != "" else np.nan for c in extra_names] for r in rows])
    results, leaks, chosen, pred_rows, importance = {}, {}, [], [], defaultdict(list)
    for kind in a.kinds.split(","):
        per_seed = {}
        lk = {"n_test": 0, "same_project": 0, "within_50m": 0}
        for seed in range(N_REP):
            f = folds(rows, kind, seed)
            preds = []
            for k in range(N_FOLD):
                tr = (f != k) & reached & (in_city if a.train == "city" else True)
                te = (f == k) & in_city
                for key, v in leak_stats(rows, f, k, tr).items():
                    lk[key] += v
                tr_idx, te_idx = np.where(tr)[0], np.where(te)[0]
                p = choose(xy, z, proj, extra, tr)
                chosen.append(list(p))
                nl, ne, obj = p
                Xtr = build(xy, z, proj, extra, tr_idx, tr_idx, True)
                Xte = build(xy, z, proj, extra, tr_idx, te_idx, False)
                m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective=obj, **BASE).fit(Xtr, z[tr_idx])
                lo = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="quantile", alpha=0.1, **BASE).fit(Xtr, z[tr_idx])
                hi = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="quantile", alpha=0.9, **BASE).fit(Xtr, z[tr_idx])
                if kind == "spatial":
                    for n_, v in zip(names() + extra_names, m.booster_.feature_importance("gain")):
                        importance[n_].append(float(v))
                pm, pl, ph = m.predict(Xte), lo.predict(Xte), hi.predict(Xte)
                dmin = cdist(xy[te_idx], xy[tr_idx]).min(1)
                for j, i in enumerate(te_idx):
                    q = {"z": z[i], "pred": float(pm[j]), "lo": float(min(pl[j], ph[j])), "hi": float(max(pl[j], ph[j])),
                         "reached": bool(reached[i]), "band": band_of(dmin[j])}
                    preds.append(q)
                    pred_rows.append({"kind": kind, "seed": seed, "site": rows[i]["site"], "z": z[i], "reached": int(reached[i]),
                                      "pred": round(q["pred"], 3), "lo": round(q["lo"], 3), "hi": round(q["hi"], 3),
                                      "dmin_km": round(float(dmin[j]), 4)})
            per_seed[seed] = summarize(preds)
            print(kind, seed, per_seed[seed]["全体"]["MAE"], flush=True)
        leaks[kind] = lk
        agg = {}
        for band in per_seed[0]:
            agg[band] = {}
            for metric in per_seed[0][band]:
                vals = [s[band][metric] for s in per_seed.values() if s[band][metric] is not None]
                agg[band][metric] = {"平均": round(float(np.mean(vals)), 3), "標準偏差": round(float(np.std(vals)), 3)} if vals else None
        results[kind] = agg
    tot = {k: sum(v) for k, v in importance.items()}
    s = sum(tot.values())
    out = {"定義": __doc__.strip(), "特徴": a.features, "学習に使う地点": a.train, "特徴の名前": names() + extra_names,
           "地点": {"使う": len(rows), "うち福岡市内": int(in_city.sum()), "答え合わせ（福岡市内・届いた）": int((in_city & reached).sum())},
           "リークの数（5 回 × 5 組の合計）": leaks, "成績": results,
           "選んだパラメータ（num_leaves, n_estimators, objective）の回数": {str(k): v for k, v in sorted(
               ((tuple(c), chosen.count(c)) for c in map(list, {tuple(c) for c in chosen})), key=lambda x: -x[1])},
           "重要度（gain の割合、場所と工事で分けた 25 回の合計）": {k: round(v / s, 4) for k, v in sorted(tot.items(), key=lambda x: -x[1])}}
    tag = a.features + ("" if a.train == "all" else "_citytrain")
    (D / f"exp2_{tag}_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    with (D / f"exp2_{tag}_preds.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(pred_rows[0].keys()))
        w.writeheader()
        w.writerows(pred_rows)
    print("リーク", json.dumps(leaks, ensure_ascii=False))
    for kind, agg in results.items():
        print(kind, "  ".join(f"{b}:{agg[b]['MAE']['平均']:.2f}±{agg[b]['MAE']['標準偏差']:.2f}" for b in agg),
              "cov80", agg["全体"]["80% 区間に入った割合"]["平均"])
    print("重要度 上位", list(out["重要度（gain の割合、場所と工事で分けた 25 回の合計）"].items())[:6])


if __name__ == "__main__":
    main()
