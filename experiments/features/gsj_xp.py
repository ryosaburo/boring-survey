"""産総研の層の特徴を、地点と同じ工事の産総研の孔を除いて作り直す（E32）。

使い方: uv run python experiments/features/gsj_xp.py
入力:   data/gsj/strata_2013.csv、data/derived/sites.csv
出力:   data/derived/gsj_features_r20_xp.csv、gsj_features_r20_hdep_xp.csv（列は gsj_features_r20.csv・gsj_features_r20_hdep.csv と同じ）
        data/derived/gsj_hole_project_xp.csv（結べた産総研の孔と工事）
なぜ: 産総研の孔の一覧は国土地盤情報の XML などを元にしており、私たちの地点と同じ孔や、同じ工事の別の孔が入っている。
      近くの地点の特徴では同じ工事の孔を除いて交差検証しているが、産総研の特徴では除いていなかった。
結び方: 産総研の孔から 10 m 以内に sites.csv の地点があるか、50 m 以内で掘った深さ（産総研の length_m と total_depth_m）の差が 0.2 m 以内なら
      同じ孔とみなし、その地点の project を付ける。
作り方: 地点ごとに、その地点の project が付いた産総研の孔を除いて、gsj_strata_features.features（R = 20 m）と gsj_variants.hdep_rows を回す。
      結べた孔の無い工事の地点は、元の表と同じ値になる（main の最後で確かめる）。
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "features"))
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from common import KX, KY, LAT0, LON0, D  # noqa: E402
from gsj_strata_features import features  # noqa: E402
from gsj_variants import hdep_rows  # noqa: E402

R = 0.02


def write(name, rows):
    with (D / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    gxy = np.array([[(float(g["lon"]) - LON0) * KX, (float(g["lat"]) - LAT0) * KY] for g in G])
    sxy = np.array([[(float(r["lon"]) - LON0) * KX, (float(r["lat"]) - LAT0) * KY] for r in S])
    selev = np.array([float(r["elev_m"]) if r["elev_m"] != "" else (float(r["dem_m"]) if r["dem_m"] != "" else np.nan) for r in S])
    # 産総研の孔と私たちの地点を結ぶ
    tree = cKDTree(sxy)
    gproj = [""] * len(G)
    link = []
    for gi, (g, p) in enumerate(zip(G, gxy)):
        cand = tree.query_ball_point(p, 0.05)
        L = float(g["length_m"] or "nan")
        best = None
        for j in sorted(cand, key=lambda j: np.hypot(*(sxy[j] - p))):
            d = float(np.hypot(*(sxy[j] - p)))
            T = float(S[j]["total_depth_m"] or "nan")
            if d <= 0.01 or abs(L - T) <= 0.2:
                best = (j, d)
                break
        if best:
            gproj[gi] = S[best[0]]["project"]
            link.append({"id": g["id"], "site": S[best[0]]["site"], "project": gproj[gi], "dist_m": round(best[1] * 1000, 1)})
    write("gsj_hole_project_xp.csv", link)
    holes_of = defaultdict(set)
    for gi, p in enumerate(gproj):
        if p:
            holes_of[p].add(gi)
    # 全部の孔で作った値（元の表と同じはず）と、工事ごとに孔を除いた値
    full, _ = features(G, gxy, sxy, selev, R)
    fullh = hdep_rows(G, gxy, sxy)
    out, outh = list(full), list(fullh)
    by_proj = defaultdict(list)
    for si, s in enumerate(S):
        if s["project"] in holes_of:
            by_proj[s["project"]].append(si)
    for p, sis in by_proj.items():
        keep = np.array([gi not in holes_of[p] for gi in range(len(G))])
        Gk = [g for g, k in zip(G, keep) if k]
        sub, _ = features(Gk, gxy[keep], sxy[sis], selev[sis], R)
        subh = hdep_rows(Gk, gxy[keep], sxy[sis])
        for si, a, b in zip(sis, sub, subh):
            out[si], outh[si] = a, b
    write("gsj_features_r20_xp.csv", [{"site": s["site"], **r} for s, r in zip(S, out)])
    write("gsj_features_r20_hdep_xp.csv", [{"site": s["site"], **r} for s, r in zip(S, outh)])
    # 確かめ：全部の孔で作った値が元の表と同じか
    for name, rows in (("gsj_features_r20.csv", full), ("gsj_features_r20_hdep.csv", fullh)):
        orig = {r["site"]: r for r in csv.DictReader((D / name).open(encoding="utf-8"))}
        bad = sum(1 for s, r in zip(S, rows) if any(str(r[k]) != orig[s["site"]][k] for k in r))
        print(name, "元の表と違う地点", bad)
    n_changed = sum(len(v) for v in by_proj.values())
    print("結べた産総研の孔", len(link), "工事", len(holes_of), "作り直した地点", n_changed)


if __name__ == "__main__":
    main()
