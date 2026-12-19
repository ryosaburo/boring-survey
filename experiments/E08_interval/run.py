"""E08：推定の幅（80% 区間）を直す。パラメータを選ぶ内側の交差検証を場所で分ける。

問い: LightGBM の分位点回帰の 80% 区間は、本当の値の 63〜67% しか含まなかった（E02・E03）。
      内側の交差検証の残差から区間を作る（距離の帯ごとの分割コンフォーマル）と 80% に近づくか。
      内側の交差検証をブロックで分けると、選ぶパラメータと MAE は変わるか。
使い方: uv run python experiments/E08_interval/run.py [--only conf_spatial]
特徴: E05/gsj20_all と同じ（近くの地点＋地形＋産総研の層、20 m 以内の孔を除く）。
区間の作り方（experiments/lib/gbm.py の interval="conformal"）:
  内側の交差検証（4 組）で選んだパラメータの残差（本当の値 − 推定）を集め、その地点から内側の学習の地点までの距離で
  0〜250 m、250 m〜1 km、1 km より遠いの 3 つに分ける。答え合わせの地点は、外側の学習の地点までの距離で同じ帯を選び、
  その帯の残差の 10% 点と 90% 点を推定に足す（帯の残差が 30 個未満なら全部の残差を使う）。
run:
  conf_project   内側は工事ごとに 4 つ（E05 と同じ）。区間だけ変える
  conf_spatial   内側も 1 km ブロック＋工事で 4 つ。区間も変える
  conflog_spatial  conf_spatial の残差を log(1 + 深さ) の差で測る（深さ 20 m 超の地点で区間に入った割合が 0.44 と
                   低かったため。2026-12-14 に足した）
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


def go(name, inner, interval="conformal"):
    rows = load()
    X, cols = load_extra(FILES, rows)
    run("E08", name, gbm_model(X, cols, inner=inner, interval=interval), SPLITS, "all",
        {"特徴": "base + terrain + gsj20", "内側の分け方": inner, "区間": "距離の帯ごとの分割コンフォーマル" + ("（log の残差）" if interval == "conformal_log" else "")}, FILES, rows)


RUNS = {"conf_project": lambda: go("conf_project", "project"), "conf_spatial": lambda: go("conf_spatial", "spatial"),
        "conflog_spatial": lambda: go("conflog_spatial", "spatial", "conformal_log")}

if __name__ == "__main__":
    main(RUNS)
