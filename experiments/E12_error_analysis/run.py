"""E12：dev の誤差はどこで大きいか、どこまで下げられそうかを数える（モデルは回さない）。

使い方: uv run python experiments/E12_error_analysis/run.py [--run E11/best]
入力:   data/exp/<run>/preds.csv（spatial の 5 回）、data/derived/sites.csv、terrain_features.csv、spt_depths.csv
出力:   experiments/E12_error_analysis/results/analysis.json（--run が E11/best のとき。ほかは analysis_<run>.json）
数えるもの（すべて dev の、福岡市内・支持層に届いた・標高のずれなしの地点）:
  地点ごとの誤差  5 回の推定の平均 − 本当の深さ（偏り）と、5 回の誤差の絶対値の平均。
  分け方          本当の深さの帯（10 m 以下・10〜20 m・20 m 超）、距離の帯（その回の学習の市内の地点から）、
                  出どころ、地形の分類（自然地形）、区、支持層の下に柔らかい層があるか。
                  それぞれ地点の数・MAE・偏りの平均。
  近い孔どうしの差  別の工事の孔の組で、距離が 50 m 以内・100 m 以内・250 m 以内のもの。組の数と、深さの差の絶対値の平均と中央値。
                  同じ工事の孔の組（50 m 以内）も並べる。近い孔どうしでもこれだけ違う、という「近くの 1 本だけから当てる
                  ときの誤差」の目安であり、推定の誤差の下限そのものではない（地形などで差の一部は説明できる）。
  掛け合わせ      本当の深さの帯 × 柔らかい層の有無、本当の深さの帯 × 地形の分類。帯ごとの誤差の和が全体の和に占める割合。
  地点ごとの表    results/sites_<run>.csv（地点・座標・本当・推定・誤差）。地図を作るときに使う。
  外れの大きい地点  誤差の絶対値の上位 20 地点（名前・深さ・推定・地形・一番近い学習の地点までの距離）。
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D, PRED_DIR, load  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


def group(items, key):
    g = defaultdict(list)
    for it in items:
        g[key(it)].append(it)
    return {k: {"地点": len(v), "MAE": round(float(np.mean([x["ae"] for x in v])), 2), "偏り（推定 − 本当）": round(float(np.mean([x["bias"] for x in v])), 2)}
            for k, v in sorted(g.items(), key=lambda kv: -len(kv[1]))}


def band(x):
    return "10 m 以下" if x["z"] <= 10 else ("10〜20 m" if x["z"] <= 20 else "20 m 超")


def pairs(rows, maxd, same):
    xy = np.array([[r["x"], r["y"]] for r in rows])
    z = np.array([r["z"] for r in rows])
    pj = np.array([r["project"] for r in rows])
    d = cdist(xy, xy)
    iu = np.triu_indices(len(rows), 1)
    m = (d[iu] < maxd) & ((pj[iu[0]] == pj[iu[1]]) if same else (pj[iu[0]] != pj[iu[1]]))
    dz = np.abs(z[iu[0]][m] - z[iu[1]][m])
    return {"組": int(m.sum()), "差の平均（m）": round(float(dz.mean()), 2) if m.any() else None,
            "差の中央値（m）": round(float(np.median(dz)), 2) if m.any() else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="E11/best")
    a = ap.parse_args()
    rows = {r["site"]: r for r in load()}
    T = {r["site"]: r for r in csv.DictReader((D / "terrain_features.csv").open(encoding="utf-8"))}
    SP = {r["site"]: r for r in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
    acc = defaultdict(lambda: {"p": [], "band": []})
    for r in csv.DictReader((PRED_DIR / a.run / "preds.csv").open(encoding="utf-8")):
        if r["split"] == "spatial" and r["reached"] == "1":
            acc[r["site"]]["p"].append(float(r["pred"]))
            acc[r["site"]]["e"] = acc[r["site"]].get("e", []) + [abs(float(r["pred"]) - float(r["z"]))]
            acc[r["site"]]["band"].append(float(r["dmin_city_km"]))
    items = []
    for s, v in acc.items():
        r = rows[s]
        lf = next((k[3:] for k, x in T[s].items() if k.startswith("lf_") and x == "1"), "") if s in T else ""
        dm = float(np.mean(v["band"]))
        items.append({"site": s, "z": r["z"], "pred": float(np.mean(v["p"])), "ae": float(np.mean(v["e"])), "bias": float(np.mean(v["p"])) - r["z"],
                      "src": r["src"], "ward": r["ward"], "lf": lf or "none", "dmin": dm,
                      "soft": SP.get(s, {}).get("soft_below50", ""), "name": r["name"]})
    ev = [r for r in rows.values() if r["reached"] and r["in_city"]]
    out = {
        "定義": __doc__.strip(), "run": a.run, "地点": len(items),
        "MAE（地点ごとの 5 回の平均の平均）": round(float(np.mean([x["ae"] for x in items])), 3),
        "本当の深さの帯": group(items, lambda x: "10 m 以下" if x["z"] <= 10 else ("10〜20 m" if x["z"] <= 20 else "20 m 超")),
        "距離の帯（5 回の平均の距離）": group(items, lambda x: "0〜250 m" if x["dmin"] < .25 else "250〜500 m" if x["dmin"] < .5 else "500 m〜1 km" if x["dmin"] < 1 else "1 km より遠い"),
        "出どころ": group(items, lambda x: x["src"]),
        "地形の分類": group(items, lambda x: x["lf"]),
        "区（番号は common.wards の順、-1 は区の外）": group(items, lambda x: x["ward"]),
        "支持層の下に柔らかい層（N 値 30 未満）がある": group(items, lambda x: x["soft"]),
        "本当の深さの帯 × 支持層の下の柔らかい層": group(items, lambda x: band(x) + "・柔らかい層" + ("あり" if x["soft"] == "1" else "なし")),
        "本当の深さの帯 × 地形の分類": group(items, lambda x: band(x) + "・" + x["lf"]),
        "誤差の合計の内訳（帯ごとの絶対誤差の和 / 全体の和）": {k: round(sum(x["ae"] for x in items if band(x) == k) / sum(x["ae"] for x in items), 3)
                                                     for k in ("10 m 以下", "10〜20 m", "20 m 超")},
        "近い孔どうしの深さの差": {
            "別の工事・50 m 以内": pairs(ev, .05, False), "別の工事・100 m 以内": pairs(ev, .1, False),
            "別の工事・250 m 以内": pairs(ev, .25, False), "同じ工事・50 m 以内": pairs(ev, .05, True)},
        "外れの大きい地点（上位 20）": [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in x.items()}
                                   for x in sorted(items, key=lambda x: -x["ae"])[:20]],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / ("sites_" + a.run.replace("/", "_") + ".csv")).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["site", "x", "y", "z", "pred", "ae", "bias", "lf", "soft", "ward", "dmin"])
        w.writeheader()
        for x in items:
            w.writerow({k: (round(x[k], 3) if isinstance(x[k], float) else x[k]) for k in w.fieldnames if k in x} | {"x": rows[x["site"]]["x"], "y": rows[x["site"]]["y"]})
    name = "analysis.json" if a.run == "E11/best" else "analysis_" + a.run.replace("/", "_") + ".json"
    (OUT / name).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("定義", "外れの大きい地点（上位 20）")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
