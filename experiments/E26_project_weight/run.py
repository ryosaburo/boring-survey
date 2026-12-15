"""E26：大きい工事の孔を軽くすると下がるか。

問い: 学習の組には、1 つの工事で何十本も掘った所がある。どの孔も同じ重みだと、その工事の場所の傾向に学習が寄る。
      答え合わせは別の場所なので、工事ごとの重みをそろえると、場所をまたいだ推定が下がる見込みがある。
決まり: 重みは学習の組の中で数える（lib/gbm2.py の proj_weight。平均 1 にそろえる）。内側の交差検証でも同じ重み。
基準: E16/both。
run:
  sqrt   1/√(同じ工事の孔の数)
  inv    1/(同じ工事の孔の数)
使い方: uv run python experiments/E26_project_weight/run.py [--only sqrt,inv]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r20_hdep.csv"]


def go(kind):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E26", kind, gbm2_model(X, cols, pw=kind), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", "重み": kind, "地点": "dev"}, FILES, rows)


RUNS = {"sqrt": lambda: go("sqrt"), "inv": lambda: go("inv")}

if __name__ == "__main__":
    main(RUNS)
