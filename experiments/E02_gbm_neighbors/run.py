"""E02：LightGBM（位置と近くの地点の値だけ）。

使い方: uv run python experiments/E02_gbm_neighbors/run.py [--only base_all]
run: base_city（福岡市内だけで学習）、base_all（周りの市町も）。特徴とパラメータの選び方は experiments/lib/gbm.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from gbm import gbm_model  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")  # random は E01 で比べたので、2026-12-14 から回さない（時間のため）
RUNS = {f"base_{t}": (lambda t=t: run("E02", f"base_{t}", gbm_model(), SPLITS, t, {"特徴": "base"})) for t in ("city", "all")}

if __name__ == "__main__":
    main(RUNS)
