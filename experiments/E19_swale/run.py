"""E19：明治期の低湿地（地理院タイル swale）を足すと下がるか。

問い: E12 で、旧水部・砂州・凹地の地点の MAE が大きかった。明治期に水域・田・湿地だった場所かを足すと下がるか。
特徴: experiments/features/swale.py（地点の画素の群、半径 100 m・300 m の中の群の割合、一番近い低湿地までの距離）。
基準: E11/best（gbm2、追加なし = E13/same_as_e11）。
run:
  swale   基準＋明治期の低湿地
使い方: uv run python experiments/E19_swale/run.py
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
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "swale_features.csv"]


def swale():
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E19", "swale", gbm2_model(X, cols), SPLITS, "all", {"特徴": "base + terrain + gsj20 + swale", "モデル": "gbm2", "地点": "dev"}, FILES, rows)


RUNS = {"swale": swale}

if __name__ == "__main__":
    main(RUNS)
