"""E09：産総研の 20 万分の 1 日本シームレス地質図 V2 の凡例（地層の時代・岩相）を足す。

使い方: uv run python experiments/E09_seamless/run.py [--only seamless_gsj20_all]
入力:   data/derived/seamless_features.csv（experiments/features/seamless.py が作る）
run:
  seamless_terrain_all   E03/terrain_all の特徴 ＋ シームレス地質図
  seamless_gsj20_all     E05/gsj20_all の特徴 ＋ シームレス地質図
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
TF, G20, SG = D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "seamless_features.csv"


def go(name, files):
    rows = load()
    X, cols = load_extra(files, rows)
    run("E09", name, gbm_model(X, cols), SPLITS, "all", {"特徴": "base + " + " + ".join(f.stem for f in files)}, files, rows)


RUNS = {"seamless_terrain_all": lambda: go("seamless_terrain_all", [TF, SG]),
        "seamless_gsj20_all": lambda: go("seamless_gsj20_all", [TF, G20, SG])}

if __name__ == "__main__":
    main(RUNS)
