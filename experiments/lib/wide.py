"""広い範囲の KuniJiban（experiments/features/build_wide.py の sites_wide.csv）を、学習にだけ使う行として足す（E21）。

決まり:
  - use=1 の地点だけ。flagged=False なら標高のずれ（flag_elev=1）も除く。
  - テスト用の地点と同じ工事（project）の地点は除く（テストの工事の情報が学習に入らないように）。
  - r["flag"]=True（答え合わせに入れない。組は common.folds が、ほかの地点で組を決めたあとに割り当てる）。in_city=0、区は -1。
  - 特徴は <元の表>_wide.csv から読む（列は元の表と同じ）。
"""
import csv

import numpy as np

from common import KX, KY, LAT0, LON0, D, holdout_part


def load_wide(flagged=False, target="n50"):
    H = holdout_part()
    S = {r["site"]: r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8"))}
    test_proj = {S[s]["project"] for s, p in H.items() if p == "test"}
    out, n_drop = [], 0
    for r in csv.DictReader((D / "sites_wide.csv").open(encoding="utf-8")):
        if r["use"] != "1" or (r["flag_elev"] == "1" and not flagged):
            continue
        if r["project"] in test_proj:
            n_drop += 1
            continue
        r["x"], r["y"] = (float(r["lon"]) - LON0) * KX, (float(r["lat"]) - LAT0) * KY
        r["z"], r["reached"] = float(r["n50_depth_m"]), r["n50_reached"] == "1"
        if target != "n50":  # 別の定義（E38）。spt_depths_wide.csv から。届かなければ下限として一番深い試験の深度（common.load と同じ）
            if not hasattr(load_wide, "alt"):
                load_wide.alt = {x["site"]: x for x in csv.DictReader((D / "spt_depths_wide.csv").open(encoding="utf-8"))}
            v = load_wide.alt[r["site"]]
            r["reached"] = v[target + "_depth"] != ""
            r["z"] = float(v[target + "_depth"]) if r["reached"] else max(float(v["max_spt_m"] or 0), float(r["n50_depth_m"]))
        r["in_city"], r["ward"], r["part"], r["flag"] = False, -1, "dev", True
        out.append(r)
    load_wide.n_drop_test_project = n_drop
    return out


def load_extra_wide(paths, rows):
    """gbm.load_extra と同じ形（rows の順の行列と列の名前）。元の表と <元>_wide.csv の両方から引く。"""
    mats, cols = [], []
    for path in paths:
        tf = {}
        for p in (path, path.with_name(path.stem + "_wide.csv")):
            tf.update({r["site"]: r for r in csv.DictReader(open(p, encoding="utf-8"))})
        cs = [k for k in next(iter(tf.values())).keys() if k != "site"]
        mats.append(np.array([[float(tf[r["site"]][k]) if tf[r["site"]][k] not in ("", "nan") else np.nan for k in cs] for r in rows]))
        cols += cs
    return np.hstack(mats), cols
