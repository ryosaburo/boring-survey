"""E29：採用した特徴（E16/both）で、パラメータの探す範囲を広げると下がるか。

問い: E15/wide（E11/best の特徴）では +0.029 ± 0.089（4/5）で、ばらつきを超えなかった。特徴が変わったので回し直す。
基準: E16/both。
run:
  wide   探す範囲を 12 通りから 24 通りに（lib/gbm2.py の GRID_WIDE）
  bag5   乱数を変えた 5 つのモデルの平均
使い方: uv run python experiments/E29_wide_grid/run.py [--only wide,bag5]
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


def go(name, **kw):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E29", name, gbm2_model(X, cols, **kw), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", **{k: str(v) for k, v in kw.items()}, "地点": "dev"}, FILES, rows)


RUNS = {"wide": lambda: go("wide", grid="wide"), "bag5": lambda: go("bag5", bag=5)}

if __name__ == "__main__":
    main(RUNS)
