"""E07：J-SHIS の表層地盤 250 m メッシュ（AVS30・増幅率・微地形区分）を足す。

使い方: uv run python experiments/E07_jshis/run.py [--only jshis_terrain_all]
入力:   data/derived/jshis_features.csv（experiments/features/jshis.py が作る）
run:
  jshis_terrain_all      E03/terrain_all の特徴 ＋ J-SHIS
  jshis_gsj20_all        E05/gsj20_all の特徴 ＋ J-SHIS
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
TF, G20, JS = D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "jshis_features.csv"


def go(name, files):
    rows = load()
    X, cols = load_extra(files, rows)
    run("E07", name, gbm_model(X, cols), SPLITS, "all", {"特徴": "base + " + " + ".join(f.stem for f in files)}, files, rows)


RUNS = {"jshis_terrain_all": lambda: go("jshis_terrain_all", [TF, JS]),
        "jshis_gsj20_all": lambda: go("jshis_gsj20_all", [TF, G20, JS])}

if __name__ == "__main__":
    main(RUNS)
