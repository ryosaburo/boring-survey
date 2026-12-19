"""E23：産総研の孔ごとの深さの特徴（E16/both で採用）の作り方を変えると、さらに下がるか。

基準: E16/both（gsj20 ＋ hdep：近い 8 孔、距離の 2 乗の逆数の重み）。
run（features/gsj_variants.py が作る。列の名前は同じで、hdep の代わりに使う）:
  k4    近い 4 孔
  k16   近い 16 孔
  p1    近い 8 孔、距離の 1 乗の逆数の重み
  k4k16 k4 と k16 の両方（列の名前が重なるので、k16 の列の名前の末尾に _k16 を付ける）
使い方: uv run python experiments/E23_gsj_hdep/run.py [--only k4,k16,p1,k4k16]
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
BASE = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]


def go(name, files, rename=()):
    rows = load()
    X, cols = load_extra(BASE + files, rows)
    cols = [c + "_k16" if i >= len(cols) - 5 and "k16" in rename else c for i, c in enumerate(cols)]
    run("E23", name, gbm2_model(X, cols), SPLITS, "all", {"特徴": "base + terrain + gsj20 + " + " + ".join(f.stem for f in files), "モデル": "gbm2", "地点": "dev"},
        BASE + files, rows)


H = lambda n: D / f"gsj_features_r20_{n}.csv"  # noqa: E731
RUNS = {"k4": lambda: go("k4", [H("hdepk4")]), "k16": lambda: go("k16", [H("hdepk16")]), "p1": lambda: go("p1", [H("hdepp1")]),
        "k4k16": lambda: go("k4k16", [H("hdepk4"), H("hdepk16")], ("k16",))}

if __name__ == "__main__":
    main(RUNS)
