"""E32：産総研の層の特徴から、地点と同じ工事の産総研の孔を除くと、成績はどれだけ変わるか（リークの確かめ）。

問い: 産総研の孔の一覧には、私たちの地点と同じ工事の孔が入っている（count.py → results/count.json。dev の答え合わせの地点の
      10.7% で、特徴に使う近い 8 孔の中に同じ工事の孔が 1 本以上ある）。近くの地点の特徴では同じ工事の孔を除いているが、
      産総研の特徴では除いていなかった。新しい場所（まだ誰も掘っていない場所）の推定の成績としては、除いたほうが正しい。
作り: features/gsj_xp.py が作る gsj_features_r20_xp.csv・gsj_features_r20_hdep_xp.csv を、元の表の代わりに使う。
      結べた孔の無い工事の地点は元の表と同じ値（確かめた）。作り直したのは 19 工事の 173 地点（use に関係なく数えた）。
基準: E16/both（同じ工事の孔を除かない）と、E11/best。
run:
  both_xp   E16/both の特徴を、同じ工事の孔を除いた版に
  best_xp   E11/best の特徴（gsj20 だけ）を、同じ工事の孔を除いた版に
使い方: uv run python experiments/E32_gsj_same_project/run.py [--only both_xp,best_xp]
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


def go(name, files):
    rows = load()
    X, cols = load_extra(files, rows)
    run("E32", name, gbm2_model(X, cols), SPLITS, "all",
        {"特徴": " + ".join(f.stem for f in files), "モデル": "gbm2", "産総研の孔": "地点と同じ工事の孔を除く", "地点": "dev"}, files, rows)


TF = D / "terrain_features.csv"
RUNS = {"both_xp": lambda: go("both_xp", [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]),
        "best_xp": lambda: go("best_xp", [TF, D / "gsj_features_r20_xp.csv"])}

if __name__ == "__main__":
    main(RUNS)
