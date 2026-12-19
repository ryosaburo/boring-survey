"""E22：第 2 期で効いたものを組み合わせる。

基準: E11/best。比べる相手は E16/both（採用。産総研の層の特徴に、孔ごとの深さの重み付き平均 5 列を足す）。
run:
  both_flag        E16/both ＋ 標高のずれで外した地点を学習にだけ戻す（E17、保留）
  both_cens        E16/both ＋ 学習の組の届かなかった地点の下限と距離（E13/cens）
  both_flag_cens   3 つ
使い方: uv run python experiments/E22_combine/run.py [--only both_flag,...]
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
TF, G20, G20D, HDEP = D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep.csv"


def go(name, flag, groups):
    rows = load(flag="train" if flag else "exclude")
    X, cols = load_extra([TF, G20, HDEP], rows)
    if flag:
        Xd, cols_d = load_extra([TF, G20D, HDEP], rows)
        assert cols == cols_d
        fl = np.array([r["flag"] for r in rows])
        X[fl] = Xd[fl]  # 外した地点は孔口標高が怪しいので、層の深さを 5 m 標高で作った版にする
    run("E22", name, gbm2_model(X, cols, groups=groups), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep" + "".join(" + " + g for g in groups), "モデル": "gbm2",
         "外した地点": "学習にだけ入れる" if flag else "使わない", "地点": "dev"}, [TF, G20, G20D, HDEP], rows)


RUNS = {"both_flag": lambda: go("both_flag", True, []), "both_cens": lambda: go("both_cens", False, ["cens"]),
        "both_flag_cens": lambda: go("both_flag_cens", True, ["cens"])}

if __name__ == "__main__":
    main(RUNS)
