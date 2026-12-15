"""E36：学習の地点に近い帯ほど MAE が上がるのはなぜか（モデルは回さない）。

入力: experiments/E12_error_analysis/results/sites_E34_avg3_xp.csv（E12 の run.py --run E34/avg3_xp。地点ごとの 5 回の平均の誤差、
      その回の学習の市内の地点までの距離の 5 回の平均 dmin、地形の分類 lf、支持層の下の柔らかい層 soft、本当の深さ z）、
      data/derived/sites.csv（工事）、common.load（dev 576 地点）
数えるもの（距離の帯ごと。帯は dmin で 0〜250 m・250〜500 m・500 m〜1 km・1 km より遠い）:
  地点の数・MAE、柔らかい層がある割合、本当の深さが 20 m を超える割合、旧水部・水部の割合。
  組（柔らかい層の有無 × 深さの帯 3 つ）ごとの MAE を、全地点の組の割合で重み付けし直した MAE（帯の地点の中身をそろえた値）。
  近い別の工事の孔との深さの差：同じ帯の地点について、250 m 以内で一番近い別の工事の dev の地点との深さの差の絶対値の平均と、その組の数。
出力: experiments/E36_near_band/results/near_band.json
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from common import load  # noqa: E402

BANDS = [("0〜250 m", 0, .25), ("250〜500 m", .25, .5), ("500 m〜1 km", .5, 1), ("1 km より遠い", 1, 99)]


def dband(z):
    return "10 m 以下" if z <= 10 else "10〜20 m" if z <= 20 else "20 m 超"


def main():
    S = list(csv.DictReader((ROOT / "experiments/E12_error_analysis/results/sites_E34_avg3_xp.csv").open(encoding="utf-8")))
    rows = {r["site"]: r for r in load()}
    xy = {s: (r["x"], r["y"]) for s, r in rows.items()}
    for s in S:
        s["z"], s["ae"], s["dmin"] = float(s["z"]), float(s["ae"]), float(s["dmin"])
        s["stratum"] = ("柔らかい層あり" if s["soft"] == "1" else "なし") + "・" + dband(s["z"])
        r = rows[s["site"]]
        best = None
        for t in S:
            if rows[t["site"]]["project"] == r["project"]:
                continue
            d = np.hypot(xy[t["site"]][0] - r["x"], xy[t["site"]][1] - r["y"])
            if d <= .25 and (best is None or d < best[0]):
                best = (d, abs(float(t["z"]) - s["z"]))
        s["nb_dz"] = best[1] if best else None
    W = Counter(s["stratum"] for s in S)
    out = {"定義": __doc__.strip(), "地点": len(S), "帯": {}}
    for name, lo, hi in BANDS:
        b = [s for s in S if lo <= s["dmin"] < hi]
        mae_s = {k: np.mean([s["ae"] for s in b if s["stratum"] == k]) for k in W if any(s["stratum"] == k for s in b)}
        wsum = sum(W[k] for k in mae_s)
        nb = [s["nb_dz"] for s in b if s["nb_dz"] is not None]
        out["帯"][name] = {
            "地点": len(b), "MAE": round(float(np.mean([s["ae"] for s in b])), 2),
            "柔らかい層がある割合": round(np.mean([s["soft"] == "1" for s in b]), 3),
            "20 m 超の割合": round(np.mean([s["z"] > 20 for s in b]), 3),
            "旧水部・水部の割合": round(np.mean([s["lf"] in ("旧水部", "水部") for s in b]), 3),
            "中身をそろえた MAE": round(float(sum(mae_s[k] * W[k] for k in mae_s) / wsum), 2),
            "250 m 以内の別の工事の孔との深さの差": {"組": len(nb), "平均（m）": round(float(np.mean(nb)), 2) if nb else None},
        }
    (Path(__file__).parent / "results").mkdir(exist_ok=True)
    (Path(__file__).parent / "results/near_band.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["帯"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
