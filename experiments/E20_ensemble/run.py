"""E20：作りの違うモデルの推定を合わせると下がるか。

作り方: gbm2.py の ens。LightGBM（基準と同じ）に、ランダムフォレスト（同じ特徴）とクリギング（位置と深さだけ。周りの市町も学習）を
        合わせる。重みは内側の交差検証の外した組の推定で、MAE が最小になる組（和 1、0.1 刻み）を回ごと・組ごとに選ぶ。
基準: E11/best。
run:
  rf        LightGBM ＋ ランダムフォレスト
  krig      LightGBM ＋ クリギング
  rf_krig   3 つ
使い方: uv run python experiments/E20_ensemble/run.py [--only rf,krig,rf_krig]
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


def go(name, ens):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E20", name, gbm2_model(X, cols, ens=ens), SPLITS, "all",
        {"特徴": "base + terrain + gsj20", "モデル": "gbm2", "合わせる": list(ens), "地点": "dev"}, FILES, rows)


RUNS = {"rf": lambda: go("rf", ("rf",)), "krig": lambda: go("krig", ("krig",)), "rf_krig": lambda: go("rf_krig", ("rf", "krig"))}

if __name__ == "__main__":
    main(RUNS)
