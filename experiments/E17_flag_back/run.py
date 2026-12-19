"""E17：標高のずれ（孔口標高と 5 m 標高の差が 5 m 以上）で外した地点を、学習にだけ戻すと下がるか。

問い: 外した dev の 203 地点は、位置か標高の書き誤りの見込みがある。目的の値（地面からの深さ）は標高の書き誤りの影響を
      受けないので、学習の地点（近くの地点の特徴の pool も）に足すと下がるか。位置が誤っていれば上がる見込み。
決まり: 答え合わせには入れない（load(flag="train")）。組はほかの地点だけで決めたあとに割り当てる（common.folds。
      ほかの地点の組は E11 と同じであることを確かめた）。産総研の層の特徴は、外した地点だけ 5 m 標高で作った版
      （gsj_features_r20_dem.csv）を使う。
run:
  flag_train   E11/best と同じ特徴・同じモデル（gbm2、追加なし）で、外した地点を学習に足す
使い方: uv run python experiments/E17_flag_back/run.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
TF, G20, G20D = D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r20_dem.csv"


def flag_train():
    rows = load(flag="train")
    X, cols = load_extra([TF, G20], rows)
    Xd, cols_d = load_extra([TF, G20D], rows)
    assert cols == cols_d
    fl = np.array([r["flag"] for r in rows])
    X[fl] = Xd[fl]
    run("E17", "flag_train", gbm2_model(X, cols), SPLITS, "all",
        {"特徴": "base + terrain + gsj20（外した地点は gsj20_dem）", "モデル": "gbm2", "外した地点": "学習にだけ入れる", "地点": "dev"},
        [TF, G20, G20D], rows)


RUNS = {"flag_train": flag_train}

if __name__ == "__main__":
    main(RUNS)
