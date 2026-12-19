"""E34：E33 の確かめで学習の表を直したあとの成績と、「地面が変わった」地点の深さを今の地面からに直すと下がるか。

直したこと（scripts/build_dataset.py、data/derived/site_overrides.csv。2026-12-15）:
  標高のずれで外した 98 地点のうち 7 地点を戻した（位置を直す 2、うち dev 1。孔口標高が仮の基準 5、うち dev 4）。
  孔口標高が仮の基準の地点（56）は、特徴に使う標高を 5 m 標高にした（前は仮の基準の値のままで、産総研の層の深さの特徴がずれていた）。
  そのため E33 より前の run とは、答え合わせの地点（dev で 5 増える）も特徴も違う。比べるのはこの E34 の中だけ。
問い: 「地面が変わった」地点（74、学習にだけ使う）は、深さが調査のときの孔口から測った値で、今の地面（5 m 標高、特徴もこれで作る）
      からの深さとは 5〜30 m 違う。深さ ＋ 5 m 標高 − 孔口標高 に直すと、学習の答えと特徴がそろう。
run:
  best_xp      E32/best_xp と同じ作り（新しい表で回し直す。基準）
  avg3_xp      E30/avg3_xp と同じ作り（新しい表で回し直す。いまのいちばん）
  avg3_xp_gc   avg3_xp で、「地面が変わった」74 地点の深さを今の地面からに直す（0 m より浅くなれば 0 m）
  avg3_xp_gca  avg3_xp で、標高のずれで学習にだけ使う地点すべて（福岡市の外の、確かめていない地点も）の深さを同じように直す
基準: avg3_xp_gc・avg3_xp_gca は avg3_xp。avg3_xp は best_xp。
使い方: uv run python experiments/E34_restore_flag/run.py [--only best_xp,avg3_xp]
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

SPLITS = ("spatial", "ward")
TF = D / "terrain_features.csv"
FILES = [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
FILES_DEM = [TF, D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]


def best_xp():
    rows = load()
    files = [TF, D / "gsj_features_r20_xp.csv"]
    X, cols = load_extra(files, rows)
    run("E34", "best_xp", gbm2_model(X, cols), SPLITS, "all",
        {"特徴": " + ".join(f.stem for f in files), "モデル": "gbm2", "産総研の孔": "地点と同じ工事の孔を除く", "地点": "dev（E33 で直した表）"}, files, rows)


def avg3(name, zfix=None):
    rows = load(flag="train") + load_wide()
    nfix = 0
    for r in rows:
        if r.get("flag") and not r["site"].startswith("kuniw_") and r["elev_m"] and r["dem_m"] and \
                (zfix == "all" or (zfix == "gc" and r.get("ground_changed") == "1")):
            r["z"] = max(0.0, r["z"] + float(r["dem_m"]) - float(r["elev_m"]))
            r["elev_m"] = r["dem_m"]
            nfix += 1
    X, cols = load_extra_wide(FILES, rows)
    Xd, cols_d = load_extra_wide(FILES_DEM, rows)
    assert cols == cols_d
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    inner = gbm2_model(X, cols)
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E34", name, model, SPLITS, "all",
        {"特徴": "base + terrain + gsj20_xp + gsj20_hdep_xp", "モデル": "gbm2 の平均（学習の地点の集め方 3 通り）",
         "深さを今の地面からに直す": zfix or "なし", "直した地点": nfix,
         "外した地点（学習だけ）": int(is_f.sum()), "広い範囲の地点（学習だけ）": int(is_w.sum()), "地点": "dev（E33 で直した表）"},
        FILES + FILES_DEM[1:2] + [D / "sites_wide.csv", D / "site_overrides.csv"], rows)


RUNS = {"best_xp": best_xp, "avg3_xp": lambda: avg3("avg3_xp"),
        "avg3_xp_gc": lambda: avg3("avg3_xp_gc", "gc"), "avg3_xp_gca": lambda: avg3("avg3_xp_gca", "all")}

if __name__ == "__main__":
    main(RUNS)
