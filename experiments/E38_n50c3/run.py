"""E38：支持層の定義を「N 値 50 以上が下 3 m も続く最初の深さ」（n50c3）に替えて、いまのいちばんの作りを回し直す。

経緯: 2026-12-15 ユーザーが主の定義を n50c3 に替えることを了承。E14 で一度試したが、表を直す前（E33 より前）で、
      広い範囲の地点を使う平均（E30/E34 の avg3）では試していない。
定義: experiments/features/spt_depths.py の n50c3_depth（福岡市・KuniJiban）、spt_depths_wide.py（広い範囲）。
      N 値 50 以上で、その下 3 m 以内の試験もすべて 50 以上である最初の試験の深度。孔がその 3 m の中で終わるときも数える。
      届かない孔は、一番深い試験の深度を下限とし、答え合わせに入れない（今の定義と同じ扱い）。
run:
  best_xp   E34/best_xp と同じ作り（基準）
  avg3_xp   E34/avg3_xp と同じ作り（3 つのモデルの平均）
答え合わせ: dev の福岡市内で n50c3 に届いた地点。今の定義（576 地点）とは物差しが違うので、E34 とは比べない。
使い方: uv run python experiments/E38_n50c3/run.py [--only best_xp]
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

T = "n50c3"
SPLITS = ("spatial", "ward")
TF = D / "terrain_features.csv"
FILES = [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
FILES_DEM = [TF, D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]
CFG = {"支持層の定義": "n50c3（N 値 50 以上が下 3 m も続く最初の深さ）", "地点": "dev（E33 で直した表）"}


def best_xp():
    rows = load(target=T)
    files = [TF, D / "gsj_features_r20_xp.csv"]
    X, cols = load_extra(files, rows)
    run("E38", "best_xp", gbm2_model(X, cols), SPLITS, "all", dict(CFG, 特徴=" + ".join(f.stem for f in files), モデル="gbm2"),
        files + [D / "spt_depths.csv"], rows)


def avg3_xp():
    rows = load(flag="train", target=T) + load_wide(target=T)
    X, cols = load_extra_wide(FILES, rows)
    Xd, _ = load_extra_wide(FILES_DEM, rows)
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    inner = gbm2_model(X, cols)
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E38", "avg3_xp", model, SPLITS, "all", dict(CFG, 特徴="base + terrain + gsj20_xp + gsj20_hdep_xp", モデル="gbm2 の平均（3 通り）",
        外した地点=int(is_f.sum()), 広い範囲の地点=int(is_w.sum())),
        FILES + FILES_DEM[1:2] + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {"best_xp": best_xp, "avg3_xp": avg3_xp}

if __name__ == "__main__":
    main(RUNS)
