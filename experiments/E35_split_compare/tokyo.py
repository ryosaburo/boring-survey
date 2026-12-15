"""E35：東京の支持層の先行研究（稲積ら 2025、MAE 1.26 m）の条件にそろえた値。

条件（論文にそろえた所）: 入力は位置と標高だけ（x, y, 5 m 標高）。地点をランダムに 7:2:1（学習・パラメータ選び・答え合わせ）。
       モデルは LightGBM。パラメータは 2 割の組の MAE が一番小さいものを 12 通りから選ぶ。
そろえていない所: 地点（福岡の dev 576 地点、福岡市内・支持層に届いた・標高のずれなし）。深さの範囲は、論文は 6〜12 m に集まる。
       そのため、答え合わせの地点のうち本当の深さが 6〜12 m のものだけの MAE も出す。
回数: 分け方の乱数を変えて 20 回。MAE は回ごとに出し、平均と標準偏差。
比べ: 同じ 20 回の分け方で、近くの孔の深さ（学習の組の一番近い孔の深さ）をそのまま使った値も出す。
使い方: uv run python experiments/E35_split_compare/tokyo.py
出力:   experiments/E35_split_compare/results/tokyo.json
"""
import itertools
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
from scipy.spatial.distance import cdist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import load  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
GRID = [dict(num_leaves=nl, learning_rate=lr, n_estimators=ne, min_child_samples=10, subsample=0.8, subsample_freq=1, verbose=-1, n_jobs=4)
        for nl, lr, ne in itertools.product((7, 15, 31), (0.03, 0.1), (200, 600))]


def main():
    rows = [r for r in load() if r["in_city"] and r["reached"]]
    X = np.array([[r["x"], r["y"], float(r["dem_m"])] for r in rows])
    z = np.array([r["z"] for r in rows])
    out = {"lgb": [], "lgb_6_12": [], "nearest": [], "nearest_6_12": [], "n_test_6_12": []}
    for seed in range(20):
        p = np.random.default_rng(seed).permutation(len(rows))
        a, b = int(0.7 * len(rows)), int(0.9 * len(rows))
        tr, va, te = p[:a], p[a:b], p[b:]
        best = min(GRID, key=lambda g: np.abs(lgb.LGBMRegressor(**g, random_state=0).fit(X[tr], z[tr]).predict(X[va]) - z[va]).mean())
        m = lgb.LGBMRegressor(**best, random_state=0).fit(X[np.r_[tr, va]], z[np.r_[tr, va]])
        pr = m.predict(X[te])
        trv = np.r_[tr, va]
        nn = z[trv][cdist(X[te, :2], X[trv, :2]).argmin(1)]
        s = (z[te] >= 6) & (z[te] <= 12)
        out["lgb"].append(float(np.abs(pr - z[te]).mean()))
        out["lgb_6_12"].append(float(np.abs(pr - z[te])[s].mean()))
        out["nearest"].append(float(np.abs(nn - z[te]).mean()))
        out["nearest_6_12"].append(float(np.abs(nn - z[te])[s].mean()))
        out["n_test_6_12"].append(int(s.sum()))
    res = {"定義": __doc__.strip(), "地点": len(rows), "答え合わせの地点（1 回）": len(te),
           "深さの標準偏差（全地点）": round(float(z.std()), 2), "深さ 6〜12 m の地点の割合": round(float(((z >= 6) & (z <= 12)).mean()), 3)}
    for k, v in out.items():
        res[k] = {"平均": round(float(np.mean(v)), 3), "標準偏差": round(float(np.std(v)), 3)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tokyo.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
