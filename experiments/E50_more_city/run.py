"""E50：位置が無くて使えていなかった福岡市の柱状図に、施設名・住所から位置を付けて足すと（2026-12-22）、誤差は下がるか。

足した孔: db/coords_manual.csv の 62 孔（2026-12-22。施設・町丁目の点、福岡市の公民館の一覧、標高で選んだ点）。
  同じ点に重なる孔を除いて使う孔は 50（experiments/lib/holdout_added.csv。dev 30・test 20）。
比べ方: 同じ組（common.folds。足した後の地点で作る）で、
  with     足した孔も学習に入れる（E38/avg3_xp と同じ作り）
  without  足した孔を学習から抜く（答え合わせには残す）
  答え合わせの地点はどちらも同じ。比べるのは、もとからあった dev の福岡市内の地点（report.py）と、足した孔の地点。
使い方: uv run python experiments/E50_more_city/run.py [--only with]  → uv run python experiments/E50_more_city/report.py
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

T = "n50c3"
SPLITS = ("spatial", "ward")
TF = D / "terrain_features.csv"
FILES = [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
FILES_DEM = [TF, D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]
ADDED = {r["site"] for r in csv.DictReader((Path(__file__).resolve().parents[1] / "lib" / "holdout_added.csv").open(encoding="utf-8"))}


def avg3(name, drop_added):
    rows = load(flag="train", target=T) + load_wide(target=T)
    X, cols = load_extra_wide(FILES, rows)
    Xd, _ = load_extra_wide(FILES_DEM, rows)
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    is_a = np.array([r["site"] in ADDED for r in rows])
    inner = gbm2_model(X, cols)
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        if drop_added:
            tr = tr[~is_a[tr]]
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E50", name, model, SPLITS, "all", {"作り": "E38/avg3_xp と同じ", "足した孔を学習から抜く": drop_added, "足した孔（dev）": int(is_a.sum())},
        FILES + FILES_DEM[1:2] + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {"with": lambda: avg3("with", False), "without": lambda: avg3("without", True)}

if __name__ == "__main__":
    main(RUNS)
