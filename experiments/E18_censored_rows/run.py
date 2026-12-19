"""E18：届かなかった地点（支持層の深さは下限だけ分かる）を学習の行に足すと下がるか。

問い: 学習の組の届かなかった地点は、これまで学習に使っていない。下限を目的の値として足すと、深い所の推定が浅すぎる偏り
      （E12：深さ 20 m 超で平均 8.04 m 浅い）が減るか。
作り方: gbm2.py の cens_rows。パラメータは届いた地点だけの内側の交差検証で選び、最後の学習にだけ足す。
run:
  lb     下限を目的の値として、重み 1 で足す
  lb_w   重み 0.5 で足す
使い方: uv run python experiments/E18_censored_rows/run.py [--only lb,lb_w]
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
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]


def go(name, mode):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E18", name, gbm2_model(X, cols, cens_rows=mode), SPLITS, "all",
        {"特徴": "base + terrain + gsj20", "モデル": "gbm2", "届かなかった地点の行": mode, "地点": "dev"}, FILES, rows)


RUNS = {"lb": lambda: go("lb", "lb"), "lb_w": lambda: go("lb_w", "lb_w")}

if __name__ == "__main__":
    main(RUNS)
