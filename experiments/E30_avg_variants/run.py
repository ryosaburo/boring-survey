"""E30：学習の地点の集め方だけを変えた 3 つのモデルの推定を平均すると下がるか。

問い: 保存した推定を平均すると、E16/both と学習の地点を変えた run（E22/both_flag・E21/wide_a）の平均で 5 回とも下がった
      （posthoc.py → results/posthoc.json。ただし組は結果を見てから選んだ）。作りを先に決めて回し直す。
作り（先に決めた）: 特徴は E16/both と同じ。次の 3 つを別々に学習し（それぞれ内側の交差検証でパラメータを選ぶ）、推定と 80% 区間の
      両端を平均する。
  (1) 今の学習の地点だけ（E16/both と同じ）
  (2) ＋ 標高のずれで外した地点（学習にだけ。層の深さは 5 m 標高で作る。E22/both_flag と同じ）
  (3) ＋ 広い範囲の KuniJiban（学習にだけ。E21 と同じ。data/derived/sites_wide.csv の、回したときの中身）
決まり: 答え合わせの地点と組は E16/both と同じ（足した地点は common.folds が組を決めたあとに割り当てる）。
基準: E16/both。
run:
  avg3   (1)(2)(3) の平均
  avg2   (1)(2) の平均（広い範囲の取得を待たずに回せる）
  avg3d  (1)(2)(4) の平均、avg4  (1)(2)(3)(4) の平均。(4) は支持層の下に柔らかい層がある孔を学習から外したもの（E24/drop と同じ）。
         (4) は posthoc.py で E24/drop を合わせると下がったのを見てから足した（2026-12-15 10:05）
  avg2_xp・avg3_xp  avg2・avg3 を、地点と同じ工事の産総研の孔を除いた特徴で（E32 の確かめ）。広い範囲の地点は、どの工事も dev の
           地点と別で学習にしか入らないので、wide の特徴は除かない表を gsj_features_r20_xp_wide.csv・gsj_features_r20_hdep_xp_wide.csv の名前で写して使う
使い方: uv run python experiments/E30_avg_variants/run.py [--only avg3,avg2]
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
FILES = [D / "terrain_features.csv", D / "gsj_features_r20.csv", D / "gsj_features_r20_hdep.csv"]
FILES_DEM = [D / "terrain_features.csv", D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep.csv"]


def go(name, use_wide, use_drop=False, xp=False):
    global FILES, FILES_DEM
    if xp:  # E32：地点と同じ工事の産総研の孔を除いた特徴（features/gsj_xp.py）。外した地点（学習だけ）の層の深さは 5 m 標高の版のまま
        FILES = [D / "terrain_features.csv", D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
        FILES_DEM = [D / "terrain_features.csv", D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]
    w = load_wide() if use_wide else []
    rows = load(flag="train") + w
    X, cols = load_extra_wide(FILES, rows) if use_wide else load_extra_wide_nowide(FILES, rows)
    Xd, cols_d = load_extra_wide(FILES_DEM, rows) if use_wide else load_extra_wide_nowide(FILES_DEM, rows)
    assert cols == cols_d
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    inner = gbm2_model(X, cols)
    parts = [~is_f & ~is_w, ~is_w] + ([~is_f] if use_wide else [])
    if use_drop:
        import csv
        S = {r["site"]: r["soft_below50"] for r in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
        soft = np.array([S.get(r["site"], "") == "1" for r in rows])
        parts.append(~is_f & ~is_w & ~soft)

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E30", name, model, SPLITS, "all",
        {"特徴": "base + terrain + gsj20 + gsj20_hdep", "モデル": "gbm2 の平均（学習の地点の集め方 %d 通り）" % len(parts),
         "柔らかい層の孔を外したモデルも": use_drop, "産総研の同じ工事の孔を除く": xp,
         "外した地点（学習だけ）": int(is_f.sum()), "広い範囲の地点（学習だけ）": int(is_w.sum()), "地点": "dev"},
        FILES + FILES_DEM[1:2] + ([D / "sites_wide.csv"] if use_wide else []), rows)


def load_extra_wide_nowide(paths, rows):
    from gbm import load_extra
    return load_extra(paths, rows)


RUNS = {"avg3": lambda: go("avg3", True), "avg2": lambda: go("avg2", False),
        "avg3d": lambda: go("avg3d", False, True), "avg4": lambda: go("avg4", True, True),
        "avg2_xp": lambda: go("avg2_xp", False, False, True), "avg3_xp": lambda: go("avg3_xp", True, False, True)}

if __name__ == "__main__":
    main(RUNS)
