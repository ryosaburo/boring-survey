"""E21：福岡市のまわりの広い範囲の KuniJiban を学習にだけ足すと下がるか。

問い: 学習の地点を増やした E17（標高のずれの地点を戻す）で 0.09 m 下がった。今の四角（北 33.90・西 130.10・南 33.40・東 130.55）の外、
      北 34.05・西 129.90・南 33.20・東 130.90 の中の地点を、福岡市の中心に近い順に取った分だけ足す
      （experiments/features/download_kunijiban_wide.py → build_wide.py。数は data/derived/sites_wide_summary.json）。
決まり: experiments/lib/wide.py（学習にだけ入れる。テスト用の地点と同じ工事は除く）。
基準: E16/both（採用。産総研の層の特徴＋孔ごとの深さ）。
run:
  wide        E16/both ＋ 広い範囲の地点（標高のずれの地点は除く）
使い方: uv run python experiments/E21_wide_kunijiban/run.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r20_hdep.csv"]


def wide():
    w = load_wide()
    rows = load() + w
    X, cols = load_extra_wide(FILES, rows)
    run("E21", "wide", gbm2_model(X, cols), SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2", "広い範囲の地点": len(w),
         "テストと同じ工事で除いた地点": load_wide.n_drop_test_project, "地点": "dev"},
        FILES + [D / "sites_wide.csv"] + [f.with_name(f.stem + "_wide.csv") for f in FILES], rows)


RUNS = {"wide": wide}

if __name__ == "__main__":
    main(RUNS)
