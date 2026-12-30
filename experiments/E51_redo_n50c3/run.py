"""E51：発表用に、ベースライン・特徴量の積み上げ・分け方の比べを、今の定義と今の表でそろえて測り直す（2026-12-22）。

経緯: E01〜E05（ベースラインと特徴の積み上げ）と E35（分け方の比べ）は、支持層の定義が n50（今は n50c3）で、
      答え合わせの地点も今と違う（E01〜E05 は全地点、E35 は dev 576）。発表の表で並べられるように、
      今の定義（n50c3）・今の表（E50 で位置を足した後の dev）・同じ組（common.folds）で回し直す。
定義: 支持層 = N 値 50 以上が下 3 m も続く最初の深さ（n50c3）。答え合わせは dev の福岡市内で届いた地点。
run（spatial = 工事＋1 km ブロック 5 回 × 5 組、ward = 区 7 組）:
  median_city    学習の市内の地点の中央値
  kriging_city   クリギング（市内の地点だけ）
  kriging_all    クリギング（周りの地点も）
  nb             LightGBM：近くの孔の 16 項目だけ
  nb_t           ＋地形 31 項目
  nb_t_g         ＋産総研の地層 21 項目（68 項目、1 つのモデル）
  3 つのモデルの平均（68 項目）は E50/with（同じ表・同じ組）を使う。
分け方の比べ（nb_t_g を分け方だけ変える。E35 と同じ考え）:
  nb_t_g_random   地点をランダムに分ける
  nb_t_g_project  工事でまとめてランダムに分ける
  nb_t_g_block    1 km ブロックで分ける（工事はまとめない）
採用・不採用は決めない（物差しをそろえる実験）。
使い方: GBM_JOBS=5 uv run python experiments/E51_redo_n50c3/run.py --only nb,nb_t
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from baselines import as_model  # noqa: E402
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402

T = "n50c3"
SPLITS = ("spatial", "ward")
TF = D / "terrain_features.csv"
G = [D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
CFG = {"支持層の定義": "n50c3", "地点": "dev（E50 で位置を足した後の表）"}


def base(m, t):
    rows = load(target=T)
    run("E51", f"{m}_{t}", as_model(m), SPLITS, t, dict(CFG, 方法=m), [D / "spt_depths.csv"], rows)


def gbm(name, files, splits=SPLITS):
    rows = load(target=T)
    if files:
        X, cols = load_extra(files, rows)
        model = gbm2_model(X, cols)
    else:
        model = gbm2_model()
    run("E51", name, model, splits, "all", dict(CFG, 特徴="近くの孔" + "".join(" + " + f.stem for f in files), モデル="gbm2（1 つ）"),
        files + [D / "spt_depths.csv"], rows)


RUNS = {
    "median_city": lambda: base("median", "city"),
    "kriging_city": lambda: base("kriging", "city"),
    "kriging_all": lambda: base("kriging", "all"),
    "nb": lambda: gbm("nb", []),
    "nb_t": lambda: gbm("nb_t", [TF]),
    "nb_t_g": lambda: gbm("nb_t_g", [TF] + G),
    "nb_t_g_random": lambda: gbm("nb_t_g_random", [TF] + G, ("random",)),
    "nb_t_g_project": lambda: gbm("nb_t_g_project", [TF] + G, ("project",)),
    "nb_t_g_block": lambda: gbm("nb_t_g_block", [TF] + G, ("spatial_point",)),
}

if __name__ == "__main__":
    main(RUNS)
