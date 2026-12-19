"""E11：テスト用の地点を取り分けたあとの dev だけで、基準と今のいちばんを回し直す（第 2 期の基準）。

使い方: uv run python experiments/E11_dev_reference/run.py [--only kriging_city,best]
run:
  kriging_city  E01/kriging_city と同じ（クリギング、福岡市内の地点だけで学習）
  kriging_all   E01/kriging_all と同じ（周りの市町も学習）
  best          E08/conflog_spatial と同じ（近くの地点＋地形＋産総研の層、内側は 1 km ブロック＋工事、log の残差の区間）
地点: dev（experiments/lib/holdout_sites.csv の part=dev）。E00〜E10 の値は全地点での値なので、第 2 期はこの run と比べる。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from baselines import as_model  # noqa: E402
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]


def best():
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E11", "best", gbm_model(X, cols, inner="spatial", interval="conformal_log"), SPLITS, "all",
        {"特徴": "base + terrain + gsj20", "内側の分け方": "spatial", "区間": "距離の帯ごとの分割コンフォーマル（log の残差）", "地点": "dev"}, FILES, rows)


RUNS = {"kriging_city": lambda: run("E11", "kriging_city", as_model("kriging"), SPLITS, "city", {"方法": "kriging", "地点": "dev"}),
        "kriging_all": lambda: run("E11", "kriging_all", as_model("kriging"), SPLITS, "all", {"方法": "kriging", "地点": "dev"}),
        "best": best}

if __name__ == "__main__":
    main(RUNS)
