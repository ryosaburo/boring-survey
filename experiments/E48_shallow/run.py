"""E48：支持層が浅い地点（5 m 未満）を見分けられるか。深さの数値ではなく「浅い確率」を出すモデルで、手がかりを足して比べる。

背景: 公式のモデル（E38/avg3_xp）は推定が 4.2 m より浅くならず、テストの浅い 17 地点を 1 つも浅いと推定しなかった
      （experiments/reports/test_check/shallow_bias.py・usefulness.py）。
作り: LightGBM の 2 値の分類（パラメータは固定、内側の調整なし）。特徴は gbm2.Feats（近い孔の深さなど、組ごとに作る）＋地点の表。
      学習 = 答え合わせの組以外の、支持層に届いた地点（福岡市・周り・標高のずれの地点）。答え合わせ = 組の福岡市内の届いた地点。
      組は common.folds（E38 と同じ。spatial 5 回、ward 1 回）。
run:
  reg      比べ：E38/avg3_xp の深さの推定（data/exp/E38/avg3_xp/preds.csv）を、浅いほど高い点数として使う
  base     E38 と同じ特徴（地形・産総研の層）
  sg       base ＋ 20 万分の 1 シームレス地質図（地表の地質。E09 の seamless_features.csv）
  fine     base ＋ 細かい地形（features/fine_terrain.py）
  both     base ＋ sg ＋ fine
指標（(回, 地点) をまとめて。± は回ごとの値の標準偏差）:
  AUC   浅い地点を浅くない地点より高く並べられた割合
  AP    平均適合率（浅い地点の割合が低いときの見分ける力）
  p≥0.5 の拾い率・当たり率   確率 0.5 以上を「浅い」としたとき、浅い地点の何割を拾ったか・「浅い」の何割が本当に浅いか
  同数の拾い率   回ごとに、本当の浅い地点と同じ数だけ確率の高い順に「浅い」としたときの拾い率
使い方: uv run python experiments/E48_shallow/run.py
"""
import csv
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D, SPLITS, folds, load  # noqa: E402
from gbm2 import Feats  # noqa: E402
from runner import Ctx  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
TH = 5.0
BASE = [D / "terrain_features.csv", D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
EXTRA = {"sg": [D / "seamless_features.csv"], "fine": [D / "fine_terrain.csv"]}
RUNS = {"base": [], "sg": ["sg"], "fine": ["fine"], "both": ["sg", "fine"]}


def table(paths, rows):
    mats, cols = [], []
    for p in paths:
        t = {r["site"]: r for r in csv.DictReader(p.open(encoding="utf-8"))}
        cs = [k for k in next(iter(t.values())) if k != "site"]
        f = lambda v: float(v) if v not in ("", "nan", None) else np.nan  # noqa: E731
        mats.append(np.array([[f(t[r["site"]][k]) if r["site"] in t else np.nan for k in cs] for r in rows]))
        cols += cs
    return np.hstack(mats), cols


def fit(Xtr, ytr, Xte, seed):
    m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=20, subsample=0.8,
                           subsample_freq=1, colsample_bytree=0.8, random_state=seed, verbose=-1)
    m.fit(Xtr, ytr)
    return m.predict_proba(Xte)[:, 1], m


def metrics(y, s, seeds):
    out = {"地点（回, 地点）": int(len(y)), "浅い地点の割合": round(float(y.mean()), 3),
           "AUC": round(float(roc_auc_score(y, s)), 3), "AP": round(float(average_precision_score(y, s)), 3)}
    per = {"AUC": [], "AP": [], "同数の拾い率": []}
    for sd in sorted(set(seeds)):
        m = seeds == sd
        per["AUC"].append(roc_auc_score(y[m], s[m])); per["AP"].append(average_precision_score(y[m], s[m]))
        k = int(y[m].sum()); top = np.argsort(-s[m])[:k]
        per["同数の拾い率"].append(y[m][top].mean())
    for k, v in per.items():
        out[k + "（回ごと）"] = [round(float(x), 3) for x in v]
    out["同数の拾い率"] = round(float(np.mean(per["同数の拾い率"])), 3)
    return out, per


def main():
    rows = load(flag="train", target="n50c3")
    c = Ctx(rows)
    y = (c.z < TH).astype(int)
    Xb, cb = table(BASE, rows)
    E = {k: table(v, rows) for k, v in EXTRA.items()}
    reg = {}
    for r in csv.DictReader((D.parent / "exp/E38/avg3_xp/preds.csv").open(encoding="utf-8")):
        reg[(r["split"], int(r["seed"]), r["site"])] = float(r["pred"])
    res, keep = {}, {}
    for split in ("spatial", "ward"):
        S = {k: [] for k in ["reg", *RUNS]}
        Y, SEED = [], []
        imp = {k: np.zeros(0) for k in RUNS}
        for seed in range(SPLITS[split]["reps"]):
            f = folds(rows, split, seed)
            for k in range(SPLITS[split]["n_fold"]):
                tr = np.where((f != k) & c.reached)[0]
                te = np.where((f == k) & c.in_city & ~c.flag & c.reached)[0]
                if len(te) == 0:
                    continue
                Y += list(y[te]); SEED += [seed] * len(te)
                S["reg"] += [-reg.get((split, seed, c.site[i]), np.nan) for i in te]
                for name, ex in RUNS.items():
                    X = np.hstack([Xb] + [E[e][0] for e in ex])
                    names = cb + sum([E[e][1] for e in ex], [])
                    F = Feats(c, X, names, (), {})
                    p, m = fit(F.build(tr, tr, True), y[tr], F.build(tr, te, False), seed)
                    S[name] += list(p)
                    g = m.booster_.feature_importance("gain")
                    imp[name] = g if imp[name].size == 0 else imp[name] + g
                    keep.setdefault(name, F.names)
        Y, SEED = np.array(Y), np.array(SEED)
        res[split] = {}
        pers = {}
        for name, s in S.items():
            s = np.array(s, float)
            ok = np.isfinite(s)
            mt, per = metrics(Y[ok], s[ok], SEED[ok])
            if name != "reg":
                pos = s >= 0.5
                mt["p≥0.5 の数"] = int(pos.sum())
                mt["p≥0.5 の拾い率"] = round(float((pos & (Y == 1)).sum() / max(Y.sum(), 1)), 3)
                mt["p≥0.5 の当たり率"] = round(float(Y[pos].mean()), 3) if pos.any() else None
            else:
                mt["推定 < 5 m の数"] = int((-s < 5).sum())
                mt["推定 < 5 m の拾い率"] = round(float(((-s < 5) & (Y == 1)).sum() / max(Y.sum(), 1)), 3)
            res[split][name] = mt
            pers[name] = per
        for name in RUNS:
            if name == "base" or split != "spatial":
                continue
            d = np.array(pers[name]["AP"]) - np.array(pers["base"]["AP"])
            res[split][name]["AP の base との差"] = {"平均": round(float(d.mean()), 3), "標準偏差": round(float(d.std(ddof=1)), 3),
                                                  "上がった回": f"{int((d > 0).sum())}/{len(d)}"}
        if split == "spatial":
            for name in ("both",):
                order = np.argsort(-imp[name])[:15]
                res[split][name]["重要度の上位"] = {keep[name][j]: round(float(imp[name][j] / imp[name].sum()), 3) for j in order}
    OUT.mkdir(exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for split, v in res.items():
        print(split)
        for name, mt in v.items():
            print(" ", name, {k: mt.get(k) for k in ("AUC", "AP", "同数の拾い率", "p≥0.5 の数", "p≥0.5 の拾い率", "p≥0.5 の当たり率", "推定 < 5 m の拾い率", "AP の base との差")})


if __name__ == "__main__":
    main()
