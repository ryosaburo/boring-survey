"""E27：近い孔を何本まで特徴に並べるか（今は 5 本）を変えると下がるか。

問い: 近い孔の深さ z1〜z5 と距離 d1〜d5、5 本の平均・標準偏差を特徴にしている。5 本は第 1 期に決めたまま比べていない。
基準: E16/both。
run:
  k3   3 本（平均・標準偏差も 3 本で）
  k8   8 本
使い方: uv run python experiments/E27_neighbor_k/run.py [--only k3,k8]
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


def go(k):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E27", f"k{k}", gbm2_model(X, cols, k_neigh=k), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", "近い孔の本数": k, "地点": "dev"}, FILES, rows)


RUNS = {"k3": lambda: go(3), "k8": lambda: go(8)}

if __name__ == "__main__":
    main(RUNS)
