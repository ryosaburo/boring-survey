"""産総研のボーリング一覧（data/gsj/strata_2013.csv、experiments/features/gsj_strata.py が作る）から、
地点ごとに「層の境目の深さ」の特徴を作る（E05）。

使い方: uv run python experiments/features/gsj_strata_features.py
出力:   data/derived/gsj_features_r20.csv、gsj_features_r200.csv（site 列と特徴の列）
        data/derived/gsj_features_summary.json（除いた孔の数など）

面（surface）: 産総研の表の列は「その層の基底面の標高」で、層が無い孔では下の層の列に同じ値が入る（GSFK0002 など）。
  そのため列をそのまま「その層より上の地層の底」の面として使う。
  沖積層、阿蘇4火砕流（大坪砂礫層と阿蘇4 の底 = 上部更新統の底の目安）、須崎層、仲原礫層、基盤岩（第三系堆積岩の列、
  空なら花崗岩の列 = 基盤岩の上面）の 5 面。コード 0 は「ちょうどその標高」、-1 は「孔底より深い（その標高より下）」。
特徴（面ごと）:
  gs_<面>_depth  地点の孔口標高（sites.csv の elev_m）− 近い 8 孔（コード 0）の距離の 2 乗の逆数で重み付けした面の標高（m）
  gs_<面>_d1     コード 0 の一番近い孔までの距離（km）
  gs_<面>_cens   その面の値がある近い 8 孔のうち、コード -1（孔底より深い）の割合
  gs_n500        500 m 以内の産総研の孔の数
リークを避けるため: 地点ごとに、その地点から R 以内の産総研の孔を使わない（答え合わせの地点の孔そのものが
  産総研の一覧に入っていることがある。2026-12-13 の確認で、私たちの地点から 20 m 以内の孔が 91 孔、うち 65 孔は
  掘った長さの差が 0.5 m 未満で同じ孔とみられる）。学習の地点にも同じ規則を当てるので、学習と答え合わせで条件は同じ。
  R = 20 m（同じ孔だけ除く）と R = 200 m（同じ工事の隣の孔も除く、厳しい側）の 2 通りを作る。
"""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D, KX, KY, LAT0, LON0, ROOT  # noqa: E402

SURF = [("alluvium", "沖積層"), ("upper_pleist", "阿蘇4火砕流"), ("suzaki", "須崎層"), ("nakabaru", "仲原礫層"), ("bedrock", None)]
K = 8


def surfaces(G):
    vals = {}
    for key, col in SURF:
        v, c = [], []
        for g in G:
            if col is None:
                col2 = "第三系堆積岩" if g["第三系堆積岩"] != "" else "花崗岩"
            else:
                col2 = col
            v.append(float(g[col2]) if g[col2] != "" else np.nan)
            c.append(int(g[col2 + "_code"]) if g[col2 + "_code"] != "" else 99)
        vals[key] = (np.array(v), np.array(c))
    return vals


def features(G, gxy, sxy, selev, R):
    """地点（sxy: km、selev: 孔口標高）ごとに、R km 以内の産総研の孔を除いて層の特徴を作る。地図用の格子の点にも使う。"""
    V = surfaces(G)
    tree = cKDTree(gxy)
    dd, ii = tree.query(sxy, k=200)
    rows, n_excl = [], 0
    for s in range(len(sxy)):
        ok = dd[s] > R
        n_excl += int((~ok).sum())
        d, i = dd[s][ok], ii[s][ok]
        row = {}
        for key, _ in SURF:
            v, c = V[key]
            has = ~np.isnan(v[i])
            i_h = i[has][:K]
            exact = c[i] == 0
            d0, i0 = d[exact & has][:K], i[exact & has][:K]
            if len(i0):
                w = 1 / np.maximum(d0, 0.01) ** 2
                row[f"gs_{key}_depth"] = round(float(selev[s] - (w * v[i0]).sum() / w.sum()), 3)
                row[f"gs_{key}_d1"] = round(float(d0[0]), 4)
            else:
                row[f"gs_{key}_depth"], row[f"gs_{key}_d1"] = "", ""
            row[f"gs_{key}_cens"] = round(float(np.mean(c[i_h] == -1)), 3) if len(i_h) else ""
        row["gs_n500"] = int((d < 0.5).sum())
        rows.append(row)
    return rows, n_excl


def main():
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    gxy = np.array([[(float(g["lon"]) - LON0) * KX, (float(g["lat"]) - LAT0) * KY] for g in G])
    sxy = np.array([[(float(r["lon"]) - LON0) * KX, (float(r["lat"]) - LAT0) * KY] for r in S])
    selev = np.array([float(r["elev_m"]) if r["elev_m"] != "" else (float(r["dem_m"]) if r["dem_m"] != "" else np.nan) for r in S])
    summary = {"定義": __doc__.strip(), "産総研の孔": len(G), "地点": len(S)}
    for R in (0.02, 0.2):
        rows, n_excl = features(G, gxy, sxy, selev, R)
        rows = [{"site": s["site"], **r} for r, s in zip(rows, S)]
        name = f"gsj_features_r{int(R * 1000)}.csv"
        with (D / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        summary[name] = {"除いた孔（地点ごとの合計）": n_excl, "近い孔が 1 km より遠い地点（基盤岩）": sum(1 for r in rows if r["gs_bedrock_d1"] == "" or r["gs_bedrock_d1"] > 1)}
    (D / "gsj_features_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "定義"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
