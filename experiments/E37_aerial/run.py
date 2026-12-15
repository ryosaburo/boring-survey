"""E37：空中写真（今と古い時期）を画像のモデルで数値にした列を足すと、MAE は下がるか。特に 20 m より深い地点で。

作り: E34/avg3_xp（3 つのモデルの平均、E33 で直した表）の特徴に、embed.py の img_features.csv の列を足す。
      列は答えを使わずに作った（主成分は福岡市の 250 m の格子の画像だけで作った）。
run:
  img_now   今の写真（1 km・450 m、各 16 列）
  img_old   古い写真 3 つの時期（1974〜78・1961〜69・1945〜50 年。各 2 大きさ × 16 列）
  img_all   4 つの時期すべて
基準: E34/avg3_xp。決まり：差 ＞ 5 回の差の標準偏差、4/5 以上、区をまるごと抜いた交差検証で上がらない。
      あわせて本当の深さが 20 m を超える地点の MAE を見る（E12 の run.py で数える）。
使い方: uv run python experiments/E37_aerial/run.py [--only img_now]
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

SPLITS = ("spatial", "ward")
TF = D / "terrain_features.csv"
FILES = [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
FILES_DEM = [TF, D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]
IMG = D / "img_features.csv"


def go(name, eras):
    rows = load(flag="train") + load_wide()
    X, cols = load_extra_wide(FILES, rows)
    Xd, cols_d = load_extra_wide(FILES_DEM, rows)
    assert cols == cols_d
    Xi, ci = load_extra_wide([IMG], rows)
    keep = [j for j, c in enumerate(ci) if c.split("_")[1] in eras]
    X = np.hstack([X, Xi[:, keep]])
    Xd = np.hstack([Xd, Xi[:, keep]])
    cols = cols + [ci[j] for j in keep]
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    inner = gbm2_model(X, cols)
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E37", name, model, SPLITS, "all",
        {"特徴": "E34/avg3_xp ＋ 空中写真 " + "・".join(eras), "画像の列": len(keep), "モデル": "gbm2 の平均（3 通り）", "地点": "dev（E33 で直した表）"},
        FILES + FILES_DEM[1:2] + [IMG, D / "sites_wide.csv"], rows)


RUNS = {"img_now": lambda: go("img_now", ("now",)), "img_old": lambda: go("img_old", ("1975", "1965", "1947")),
        "img_all": lambda: go("img_all", ("now", "1975", "1965", "1947"))}

if __name__ == "__main__":
    main(RUNS)
