"""E05：LightGBM（近くの地点＋地形）に、産総研のボーリング一覧から作った「層の境目の深さ」の特徴を足す。

使い方: uv run python experiments/E05_gsj_strata/run.py [--only gsj20_all]
入力:   data/derived/terrain_features.csv、data/derived/gsj_features_r20.csv / r200.csv
        （experiments/features/gsj_strata.py → gsj_strata_features.py が作る）
run:
  gsj20_all   地形＋層（地点から 20 m 以内の産総研の孔を使わない = 同じ孔だけ除く）
  gsj200_all  地形＋層（200 m 以内を使わない = 同じ工事の隣の孔も除く、厳しい側）
  gsjonly20_all  近くの地点＋層（地形なし。層だけの効果を見る）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")  # random は E01 で比べたので、2026-12-14 から回さない（時間のため）


def go(name, files):
    rows = load()
    X, cols = load_extra(files, rows)
    run("E05", name, gbm_model(X, cols), SPLITS, "all", {"特徴": "base + " + " + ".join(f.stem for f in files)}, files, rows)


TF, G20, G200 = D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r200.csv"
RUNS = {"gsj20_all": lambda: go("gsj20_all", [TF, G20]),
        "gsj200_all": lambda: go("gsj200_all", [TF, G200]),
        "gsjonly20_all": lambda: go("gsjonly20_all", [G20])}

if __name__ == "__main__":
    main(RUNS)
