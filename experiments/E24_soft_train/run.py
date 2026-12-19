"""E24：支持層のすぐ下に柔らかい層がある孔（薄い硬い層で N 値 50 になった孔）を、学習から外すか軽くすると下がるか。

問い: E12 で、こうした孔（dev の 21%）の MAE は 6.29 m で、推定が深すぎた。こうした孔の深さは近くの孔と合わないことが多く、
      学習と近くの地点の特徴の pool に入れると、ほかの地点の推定を乱している見込みがある。
決まり: 答え合わせには全部の地点を残す（物差しは E11・E16 と同じ）。学習の組の中の該当する孔だけを外す・軽くする。
      判定に使う soft_below50 は学習の組の孔の値だけを使う（答え合わせの地点の値は使わない）。
基準: E16/both。
run:
  drop    学習の組から外す（近くの地点の特徴の pool からも外れる）
使い方: uv run python experiments/E24_soft_train/run.py
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r20_hdep.csv"]


def drop():
    rows = load()
    X, cols = load_extra(FILES, rows)
    S = {r["site"]: r for r in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
    soft = np.array([S[r["site"]]["soft_below50"] == "1" for r in rows])
    inner = gbm2_model(X, cols)

    def model(c, tr, te):
        return inner(c, tr[~soft[tr]], te)
    run("E24", "drop", model, SPLITS, "all", {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2",
                                               "学習から外す": "soft_below50=1（学習の組の孔だけ）", "外す孔": int(soft.sum()), "地点": "dev"},
        FILES + [D / "spt_depths.csv"], rows)


RUNS = {"drop": drop}

if __name__ == "__main__":
    main(RUNS)
