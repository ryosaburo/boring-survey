"""E55：近くの井戸で岩が出た深さ（全国地下水資料台帳）を足すと、誤差は下がるか（2026-12-26）。
base 井戸なし（E54/after と同じ作り）、wells 井戸 7 項目を足す、shuf 岩の深さを井戸どうしで入れ替えた偽物を足す。
LightGBM 1 つ、支持層の定義 n50c3、spatial 5 回。使い方: GBM_JOBS=3 uv run python experiments/E55_wells/run.py --only wells"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common, runner  # noqa: E402
from cli import main  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402


def go(name, add):
    rows = common.load(target="n50c3"); F = [common.D / f for f in ["terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv"] + add]
    X, cols = load_extra(F, rows); print(name, len(rows), "地点", len(cols), "列", flush=True)
    runner.run("E55", name, gbm2_model(X, cols), ("spatial",), "all", {"井戸": name, "支持層の定義": "n50c3"}, F, rows)


if __name__ == "__main__":
    main({"base": lambda: go("base", []), "wells": lambda: go("wells", ["wells_features.csv"]), "shuf": lambda: go("shuf", ["wells_features_shuf.csv"])})
