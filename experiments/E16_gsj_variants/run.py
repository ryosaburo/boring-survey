"""E16：産総研の層の特徴の作り方を変えると下がるか。

基準: E11/best（gsj_features_r20.csv：地点の孔口標高 − 近い 8 孔の層の底の標高の重み付き平均）。
run（features/gsj_variants.py が作る）:
  dem    地点の標高に 5 m 標高を使う（地図の格子と同じ作り方。孔口標高の書き誤りの影響を受けない）
  hdep   産総研の孔ごとの「孔口からの層の深さ」を重み付き平均する（地点の標高を使わない）
  both   元の特徴に hdep の 5 列を足す
使い方: uv run python experiments/E16_gsj_variants/run.py [--only dem,hdep,both]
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
TF = D / "terrain_features.csv"


def go(name, files):
    rows = load()
    X, cols = load_extra(files, rows)
    run("E16", name, gbm2_model(X, cols), SPLITS, "all", {"特徴": "base + " + " + ".join(f.stem for f in files), "モデル": "gbm2", "地点": "dev"}, files, rows)


RUNS = {"dem": lambda: go("dem", [TF, D / "gsj_features_r20_dem.csv"]),
        "hdep": lambda: go("hdep", [TF, D / "gsj_features_r20_hdep.csv"]),
        "both": lambda: go("both", [TF, D / "gsj_features_r20.csv", D / "gsj_features_r20_hdep.csv"])}

if __name__ == "__main__":
    main(RUNS)
