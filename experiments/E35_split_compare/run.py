"""E35：同じモデルで分け方だけを変えると、MAE はどれだけ変わるか（先行研究と同じ物差しの数字を出す）。

問い: 先行研究（東京の支持層、MAE 1.26 m）は地点をランダムに分けた値。福岡のいまのいちばん（E34/avg3_xp、4.52 m）は
      工事＋1 km ブロックで分けた値。分け方だけを変えた値を並べ、近くに同じ工事の孔がある分の差を数える。
作り: E34/avg3_xp と同じモデル（E34_restore_flag/run.py の avg3 をそのまま使う）。答え合わせの地点も同じ（dev 576）。
      近くの地点の特徴は、答え合わせの地点では同じ工事の孔も使う（gbm2 の Feats.build(same_out=False)）。
      そのため、ランダムに分けると同じ工事の隣の孔の深さが特徴に入る。
run（分け方ごとに 1 run。どれも 5 回 × 5 組）:
  avg3_random   地点をランダムに分ける（common.folds の random）
  avg3_project  工事でまとめてランダムに分ける。ブロックは使わない（common.folds の project、E35 で足した）
  avg3_block    1 km ブロックで分ける。工事はまとめない（common.folds の spatial_point）
  工事＋ブロック（spatial）は E34/avg3_xp の値を使う。
採用・不採用は決めない（物差しを並べる実験）。東京の論文の条件にそろえた値は tokyo.py。
使い方: uv run python experiments/E35_split_compare/run.py [--only avg3_random]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import importlib.util  # noqa: E402

from cli import main  # noqa: E402

_spec = importlib.util.spec_from_file_location("e34_run", Path(__file__).resolve().parents[1] / "E34_restore_flag" / "run.py")
e34 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e34)



def go(name, split):
    e34.SPLITS = (split,)
    orig = e34.run

    def run2(exp_id, n, model, splits, train, config, inputs, rows):
        return orig("E35", name, model, splits, train, dict(config, 分け方の比べ=split), inputs, rows)
    e34.run = run2
    try:
        e34.avg3(name)
    finally:
        e34.run = orig


RUNS = {"avg3_random": lambda: go("avg3_random", "random"), "avg3_project": lambda: go("avg3_project", "project"),
        "avg3_block": lambda: go("avg3_block", "spatial_point")}

if __name__ == "__main__":
    main(RUNS)
