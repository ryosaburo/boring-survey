"""E13：近くの地点の特徴を増やすと下がるか（gbm2.py の groups）。

使い方: uv run python experiments/E13_neighbor_features/run.py [--only same_as_e11,elevadj,...]
基準: E11/best（dev、近くの地点＋地形＋産総研の層、内側は 1 km ブロック＋工事、log の残差の区間）。
run:
  same_as_e11  追加なし。E11/best と同じ推定になるかを確かめる（gbm2.py が gbm.py と同じか）
  elevadj      近い地点の支持層の標高を自分の地点に引き継いだ深さ
  dir          近い 3 地点への向き
  samelf       同じ地形の分類で一番近い地点の深さと距離
  nthr         近い地点の N 値 30・20 の深さ
  cens         学習の組の届かなかった地点の下限と距離
  all5         上の 5 つを全部
  soft         近い地点の「支持層のすぐ下に柔らかい層がある」の割合（E12 の分析から 2026-12-15 に足した）
  c3           近い地点の「N 値 50 が下 3 m も続く深さ」（同上）
特徴の中身と、リークを避ける決まりは experiments/lib/gbm2.py の冒頭。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model, load_aux  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]
AUX = [D / "spt_depths.csv"]


def go(name, groups):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E13", name, gbm2_model(X, cols, groups=groups, aux=load_aux(rows)), SPLITS, "all",
        {"特徴": "base + terrain + gsj20" + "".join(" + " + g for g in groups), "モデル": "gbm2", "地点": "dev"}, FILES + AUX, rows)


G = ["elevadj", "dir", "samelf", "nthr", "cens"]
RUNS = {"same_as_e11": lambda: go("same_as_e11", [])}
RUNS.update({g: (lambda g=g: go(g, [g])) for g in G})
RUNS["all5"] = lambda: go("all5", G)
RUNS["soft"] = lambda: go("soft", ["soft"])
RUNS["c3"] = lambda: go("c3", ["c3"])

if __name__ == "__main__":
    main(RUNS)
