"""E01：地図のデータを使わない基準の方法（全体の中央値・最寄りの地点・距離の重み付き平均・クリギング）。

使い方: uv run python experiments/E01_baselines/run.py [--only kriging_city,...]
run の名前: <方法>_<学習に使う地点>（city = 福岡市内だけ、all = 周りの市町も）。分け方は 4 通りすべて。
方法の定義は experiments/lib/baselines.py、評価の定義は experiments/lib/common.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from baselines import as_model  # noqa: E402
from cli import main  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "spatial_point", "random", "ward")
RUNS = {f"{m}_{t}": (lambda m=m, t=t: run("E01", f"{m}_{t}", as_model(m), SPLITS, t, {"方法": m}))
        for t in ("city", "all") for m in ("median", "nearest", "idw", "kriging")}

if __name__ == "__main__":
    main(RUNS)
