"""E25：座標を回した軸を特徴に足すと下がるか。

問い: 木は x・y の軸に平行にしか分けられない。海岸線や谷は斜めに走るので、15 度ごとに回した軸（10 本）を足すと、
      斜めの境目を少ない分け方で学べる見込みがある。
基準: E16/both。
run:
  rot   E16/both ＋ 回した軸 10 本（lib/gbm2.py の rot）
使い方: uv run python experiments/E25_rot_coords/run.py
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


def rot():
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E25", "rot", gbm2_model(X, cols, groups=["rot"]), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep + rot", "モデル": "gbm2", "地点": "dev"}, FILES, rows)


RUNS = {"rot": rot}

if __name__ == "__main__":
    main(RUNS)
