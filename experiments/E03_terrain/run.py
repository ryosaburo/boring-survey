"""E03：LightGBM に地形の特徴（標高・起伏・傾斜・地形分類）を足す。

使い方: uv run python experiments/E03_terrain/run.py [--only terrain_all]
入力:   data/derived/terrain_features.csv（experiments/features/terrain.py が作る）
run: terrain_city、terrain_all。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")  # random は E01 で比べたので、2026-12-14 から回さない（時間のため）
TF = D / "terrain_features.csv"


def go(t):
    rows = load()
    X, cols = load_extra([TF], rows)
    run("E03", f"terrain_{t}", gbm_model(X, cols), SPLITS, t, {"特徴": "base + terrain"}, [TF], rows)


RUNS = {f"terrain_{t}": (lambda t=t: go(t)) for t in ("city", "all")}

if __name__ == "__main__":
    main(RUNS)
