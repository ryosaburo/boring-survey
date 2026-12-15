"""E28：近い孔の深さの平均からのずれを学ぶと下がるか。

問い: 今は深さそのものを学んでいる。近い孔の重み付き平均（idw16）や 5 本の平均（z_mean5）を出発点にして、
      そこからのずれだけを学ぶと、木の分け方を地形や層の違いに使える見込みがある。
決まり: 学習の行の出発点は、同じ工事の孔を除いて作った値（学習の特徴と同じ）。推定は「出発点 ＋ 学んだずれ」。
基準: E16/both。
run:
  idw16    出発点 = 近い 16 孔の距離の逆数の重み付き平均
  zmean5   出発点 = 近い 5 孔の平均
使い方: uv run python experiments/E28_offset/run.py [--only idw16,zmean5]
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


def go(name, col):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E28", name, gbm2_model(X, cols, offset=col), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", "出発点": col, "地点": "dev"}, FILES, rows)


RUNS = {"idw16": lambda: go("idw16", "idw16"), "zmean5": lambda: go("zmean5", "z_mean5")}

if __name__ == "__main__":
    main(RUNS)
