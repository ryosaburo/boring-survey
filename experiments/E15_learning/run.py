"""E15：学び方を変えると下がるか（gbm2.py の target・grid・bag）。

基準: E11/best（同じ特徴。gbm2 で追加なし = E13/same_as_e11 と同じ）。
run:
  log      log(1 + 深さ) を学んで戻す
  sqrt     深さの平方根を学んで戻す
  wide     パラメータの探す範囲を広げる（葉の数 3 × 木の数と学習率 2 × 損失 l1・Huber × 葉の最小の数 10・40 = 24 通り）
  bag5     乱数を変えた 5 つのモデルの平均（パラメータは基準と同じ選び方）
E12 で、深さ 20 m 超の地点は推定が平均 8.04 m 浅く、10 m 以下の地点は平均 3.51 m 深かった（真ん中に寄る）。
使い方: uv run python experiments/E15_learning/run.py [--only log,sqrt,wide,bag5]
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


def go(name, **kw):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E15", name, gbm2_model(X, cols, **kw), SPLITS, "all", {"特徴": "base + terrain + gsj20", "モデル": "gbm2", "学び方": kw, "地点": "dev"}, FILES, rows)


RUNS = {"log": lambda: go("log", target="log"), "sqrt": lambda: go("sqrt", target="sqrt"),
        "wide": lambda: go("wide", grid="wide"), "bag5": lambda: go("bag5", bag=5)}

if __name__ == "__main__":
    main(RUNS)
