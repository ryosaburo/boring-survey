"""E10：LightGBM の残差をクリギングで補間して足す（回帰クリギング）。

問い: LightGBM（E05/gsj20_all の特徴）の誤差は場所ごとにまとまっていて、近くの地点の残差から直せるか。
作り方（experiments/lib/gbm.py の resid_krige=True）:
  パラメータを選ぶ内側の交差検証（4 組）で出した、学習の地点の「外した組での残差」（本当の値 − 推定）を使う
  （学習の地点そのものでの残差は 0 に近く、補間に使えないため）。その残差を通常クリギング（E01 と同じ）で
  答え合わせの地点に補間し、推定と区間に足す。区間は E08 の距離の帯ごとの分割コンフォーマル。
使い方: uv run python experiments/E10_resid_kriging/run.py
run:
  rk_project   内側は工事ごとに 4 つ（E08/conf_project に残差の補間を足したもの）
  rk_spatial   内側も 1 km ブロック＋工事で 4 つ（E08/conf_spatial に足したもの）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv"]


def go(name, inner):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E10", name, gbm_model(X, cols, inner=inner, interval="conformal", resid_krige=True), SPLITS, "all",
        {"特徴": "base + terrain + gsj20", "内側の分け方": inner, "区間": "距離の帯ごとの分割コンフォーマル", "残差のクリギング": True}, FILES, rows)


RUNS = {"rk_project": lambda: go("rk_project", "project"), "rk_spatial": lambda: go("rk_spatial", "spatial")}

if __name__ == "__main__":
    main(RUNS)
