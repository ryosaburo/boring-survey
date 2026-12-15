"""交差検証の回し方（すべての実験で共通）。

run(exp_id, name, model, splits, train, config, inputs) が、分け方ごと・回ごと・組ごとに
  学習 = 答え合わせの組以外の、支持層に届いた地点（train="city" なら福岡市内の地点だけ）
  答え合わせ = 答え合わせの組の福岡市内の地点（届かなかった地点も入れ、下限の確認に使う）
を作って model(ctx, tr_idx, te_idx) を呼び、推定を data/exp/<実験>/<run>/preds.csv に、成績とリークの数を
experiments/<実験>/results/<run>/results.json に書く（record.Run）。
model は dict を返す: pred, lo, hi（80% 区間）、任意で importance（{特徴の名前: gain}）と params（選んだパラメータ）。
"""
import csv
from collections import Counter, defaultdict

import numpy as np
from scipy.spatial.distance import cdist

from common import D, EXP, SPLITS, aggregate, band_of, folds, leak_stats, load, summarize, test_mode
from record import Run


class Ctx:
    def __init__(self, rows):
        self.rows = rows
        self.xy = np.array([[r["x"], r["y"]] for r in rows])
        self.z = np.array([r["z"] for r in rows])
        self.reached = np.array([r["reached"] for r in rows])
        self.in_city = np.array([r["in_city"] for r in rows])
        self.proj = np.array([r["project"] for r in rows])
        self.elev = np.array([float(r["elev_m"]) if r["elev_m"] != "" else float(r["dem_m"]) for r in rows])
        self.dem = np.array([float(r["dem_m"]) if r["dem_m"] != "" else np.nan for r in rows])
        self.site = [r["site"] for r in rows]
        self.flag = np.array([bool(r.get("flag")) for r in rows])  # 学習にだけ使う地点（答え合わせに入れない）


def run(exp_id, name, model, splits=("spatial",), train="all", config=None, inputs=(), rows=None):
    rows = rows or load()
    if test_mode():
        # テスト：学習 = dev の全地点、答え合わせ = テスト用の福岡市内の地点。run の名前に __test を付け、TEST_LOG.md に残す
        assert any(r["part"] == "test" for r in rows), "BS_TEST=1 なのに rows にテスト用の地点が無い（load('all') で読む）"
        splits, name = ("holdout",), name + "__test"
    else:
        assert all(r.get("part") == "dev" for r in rows), "テスト用の地点が rows に入っている（BS_TEST=1 のときだけ使う）"
    c = Ctx(rows)
    rec = Run(exp_id, name, dict(config or {}, 分け方=list(splits), 学習に使う地点=train), [D / "sites.csv", *inputs])
    results, leaks, per_seed_all = {}, {}, {}
    importance, params = defaultdict(float), Counter()
    pred_rows = []
    for kind in splits:
        per_seed = {}
        lk = {"n_test": 0, "same_project": 0, "within_50m": 0}
        for seed in range(SPLITS[kind]["reps"]):
            f = folds(rows, kind, seed)
            preds = []
            for k in range(SPLITS[kind]["n_fold"]):
                tr = (f != k) & c.reached & (c.in_city if train == "city" else True)
                te = (f == k) & c.in_city & ~c.flag
                if te.sum() == 0:
                    continue
                for key, v in leak_stats(rows, f, k, tr).items():
                    lk[key] += v
                tr_idx, te_idx = np.where(tr)[0], np.where(te)[0]
                # 学習の組の全地点（届かなかった地点も含む）。gbm2 の cens の特徴だけが使う
                c.train_all = np.where((f != k) & (c.in_city if train == "city" else True))[0]
                out = model(c, tr_idx, te_idx)
                if "importance" in out and kind == "spatial":
                    for n_, v in out["importance"].items():
                        importance[n_] += v
                if "params" in out:
                    params[str(out["params"])] += 1
                dmin = cdist(c.xy[te_idx], c.xy[tr_idx]).min(1)
                city_tr = np.where(tr & c.in_city)[0]
                dmin_c = cdist(c.xy[te_idx], c.xy[city_tr]).min(1)
                for j, i in enumerate(te_idx):
                    lo, hi = sorted((float(out["lo"][j]), float(out["hi"][j])))
                    q = {"z": c.z[i], "pred": float(out["pred"][j]), "lo": lo, "hi": hi, "reached": bool(c.reached[i]),
                         "band": band_of(dmin_c[j])}
                    preds.append(q)
                    pred_rows.append({"split": kind, "seed": seed, "fold": k, "site": c.site[i], "z": c.z[i], "reached": int(c.reached[i]),
                                      "pred": round(q["pred"], 3), "lo": round(lo, 3), "hi": round(hi, 3),
                                      "dmin_km": round(float(dmin[j]), 4), "dmin_city_km": round(float(dmin_c[j]), 4)})
            per_seed[seed] = summarize(preds)
            print(exp_id, name, kind, seed, per_seed[seed]["全体"]["MAE"], flush=True)
        leaks[kind] = lk
        results[kind] = aggregate(per_seed)
        per_seed_all[kind] = {s: v["全体"]["MAE"] for s, v in per_seed.items()}
    s = sum(importance.values()) or 1
    out = {"実験": exp_id, "run": name, "設定": rec.meta["設定"], "リークの数（全回・全組の合計）": leaks, "成績": results,
           "回ごとの MAE（全体）": per_seed_all}
    if params:
        out["選んだパラメータの回数"] = dict(params.most_common())
    if importance:
        out["重要度（gain の割合、場所と工事で分けた全回の合計）"] = {k: round(v / s, 4) for k, v in sorted(importance.items(), key=lambda x: -x[1])}
    with (rec.pred_dir / "preds.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(pred_rows[0].keys()))
        w.writeheader()
        w.writerows(pred_rows)
    rec.finish(out)
    if test_mode():
        a = results["holdout"]
        line = (f"| {rec.meta['始め']} | {exp_id}/{name} | {rec.meta['コミット']} | {a['全体']['答え合わせの数（届いた）']['平均']:.0f} | "
                f"{a['全体']['MAE']['平均']:.3f} | {a['1 km より遠い']['MAE']['平均'] if a['1 km より遠い']['MAE'] else '—'} | "
                f"{a['全体']['80% 区間に入った割合']['平均']} |\n")
        log = EXP / "TEST_LOG.md"
        if not log.exists():
            log.write_text("# テスト用の地点で答え合わせした記録\n\n回すたびに runner.run が 1 行足す（消さない）。学習 = dev の全地点、"
                           "答え合わせ = テスト用の福岡市内・支持層に届いた地点（experiments/lib/holdout.py）。\n\n"
                           "| 日時 | run | コミット | 地点 | MAE | MAE（1 km より遠い） | 80% 区間に入った割合 |\n|---|---|---|---|---|---|---|\n",
                           encoding="utf-8")
        with log.open("a", encoding="utf-8") as fh:
            fh.write(line)
    for kind, agg in results.items():
        print(f"== {exp_id}/{name} {kind}", "  ".join(f"{b}:{agg[b]['MAE']['平均']:.2f}" for b in agg if agg[b]["MAE"]),
              "cov80", agg["全体"]["80% 区間に入った割合"]["平均"], "リーク", leaks[kind])
    return out
