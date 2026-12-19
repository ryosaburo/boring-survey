"""E14：支持層の定義を「N 値 50 以上が下 3 m も続く最初の深さ」に変えると、推定の誤差はどうなるか。

問い: E12 で、支持層（N 値 50 以上が初めて出た深さ）のすぐ下に N 値 30 未満の層がある地点が dev の 21%（121 / 571）あり、
      その MAE は 6.29 m（ほかは 4.25 m）であった。外れの大きい地点の多くは、埋立地の深さ 1〜4 m の薄い硬い層で N 値 50 に
      なった孔である。薄い硬い層を支持層と数えない定義にすると、推定しやすくなるか。
定義（experiments/features/spt_depths.py の n50c3_depth）: N 値 50 以上で、その下 3 m 以内の試験もすべて N 値 50 以上である
      最初の試験の深度。dev の市内の届いた 571 地点のうち 166 地点で深さが変わり（中央値 12.15 m → 20.15 m）、12 地点は届かない。
注意: 目的の値が変わるので、MAE は E11 と同じ物差しではない。同じ定義の中でクリギングと比べる。
使い方: uv run python experiments/E14_support_def/run.py [--only kriging_city,kriging_all,best,both]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from baselines import as_model  # noqa: E402
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]
T = "n50c3"


def best():
    rows = load(target=T)
    X, cols = load_extra(FILES, rows)
    run("E14", "best", gbm_model(X, cols, inner="spatial", interval="conformal_log"), SPLITS, "all",
        {"特徴": "base + terrain + gsj20", "支持層の定義": T, "地点": "dev"}, FILES + [D / "spt_depths.csv"], rows)


RUNS = {"kriging_city": lambda: run("E14", "kriging_city", as_model("kriging"), SPLITS, "city", {"方法": "kriging", "支持層の定義": T, "地点": "dev"},
                                    [D / "spt_depths.csv"], load(target=T)),
        "kriging_all": lambda: run("E14", "kriging_all", as_model("kriging"), SPLITS, "all", {"方法": "kriging", "支持層の定義": T, "地点": "dev"},
                                   [D / "spt_depths.csv"], load(target=T)),
        "best": best, "both": lambda: both()}


def both():
    """第 2 期で採用した特徴（E16/both：gsj20 ＋ 孔ごとの深さ）を、別の定義でも回す（2026-12-15 追加）。"""
    from gbm2 import gbm2_model
    files = FILES + [D / "gsj_features_r20_hdep.csv"]
    rows = load(target=T)
    X, cols = load_extra(files, rows)
    run("E14", "both", gbm2_model(X, cols), SPLITS, "all", {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", "支持層の定義": T, "地点": "dev"},
        files + [D / "spt_depths.csv"], rows)

if __name__ == "__main__":
    main(RUNS)
