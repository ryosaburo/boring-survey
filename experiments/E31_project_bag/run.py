"""E31：学習の組の工事を抜き出して学習した複数のモデルを平均すると下がるか。

問い: E30 の前の数え（E30_avg_variants/posthoc.py）で、学習の地点が違うモデルの推定を平均すると下がった。
      地点を足さなくても、学習の組の工事を 80% ずつ抜き出して学習したモデルを平均すれば、同じように推定のぶれが減る見込みがある。
作り: パラメータは E16/both と同じく内側の交差検証で選ぶ。最後の学習だけを、工事を 80% ずつ抜き出して 5 回（乱数 1000〜1004）行い、
      推定を平均する（lib/gbm2.py の pbag）。近くの地点の特徴は学習の組全体で作ったまま。区間は E16/both と同じ内側の残差から作る。
基準: E16/both。
run:
  pbag5     5 回、80%
  pbag10_6  10 回、60%
使い方: uv run python experiments/E31_project_bag/run.py [--only pbag5,pbag10_6]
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


def go(name, n, frac):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E31", name, gbm2_model(X, cols, pbag=n, pfrac=frac), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", "工事を抜き出す回数": n, "抜き出す割合": frac, "地点": "dev"}, FILES, rows)


RUNS = {"pbag5": lambda: go("pbag5", 5, 0.8), "pbag10_6": lambda: go("pbag10_6", 10, 0.6)}

if __name__ == "__main__":
    main(RUNS)
