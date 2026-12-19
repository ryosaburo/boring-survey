"""いくつかの run の推定を、同じ地点・同じ組・同じ距離の帯でそろえて比べる。

使い方: uv run python experiments/lib/compare.py --split spatial --ref E01/kriging_city --runs E03/terrain_all E05/strata \
          --out experiments/E05_gsj_strata/results/compare_spatial.json
入力:   data/exp/<実験>/<run>/preds.csv
そろえ方:
  答え合わせの地点は、福岡市内で支持層に届いた地点。組の割り当てはどの run も同じ（common.folds）。
  すべての run で答え合わせの (回, 地点) がそろっていることを確かめる（そろわなければ止まる）。
  距離の帯は、基準の run の dmin_city_km（その回の学習の組にある福岡市内の届いた地点の中で一番近いものまでの距離）。
  各 run の MAE を回ごとに出し、平均と標準偏差を出す。基準との差（基準 − run、正なら run のほうが小さい）も回ごとに出し、
  平均と標準偏差と「下がった回数」を数える。80% 区間に入った割合も出す。
面積で重み付けした MAE（spatial のときだけ）: 帯ごとの MAE（回の平均）を、福岡市の面積のうちその帯に入る割合で重み付けして足す。
  割合は data/derived/plan_stats.json の cover_both（福岡市の柱状図と KuniJiban の市内の地点からの距離。100 m 格子）の差。
  答え合わせの帯は学習の組の地点からの距離なので、面積の帯と定義が完全には同じでない（目安の値）。
組ごとの MAE（ward のときだけ）: 区ごとの MAE。
"""
import argparse
import csv
import json
from collections import defaultdict

import numpy as np

from common import BANDS, D, PRED_DIR, ROOT, band_of, wards


def read(run, split):
    out = {}
    for r in csv.DictReader((PRED_DIR / run / "preds.csv").open(encoding="utf-8")):
        if r["split"] == split:
            out[(int(r["seed"]), r["site"])] = r
    return out


def compare(split, ref, runs):
    names = [ref] + [r for r in runs if r != ref]
    preds = {n: read(n, split) for n in names}
    keys = sorted(k for k, v in preds[ref].items() if v["reached"] == "1")
    for n, p in preds.items():
        missing = [k for k in keys if k not in p]
        assert not missing, (n, len(missing))
    band = {k: band_of(float(preds[ref][k]["dmin_city_km"])) for k in keys}
    seeds = sorted({k[0] for k in keys})
    groups = ["全体"] + [b[2] for b in BANDS]
    mae, cov = defaultdict(dict), defaultdict(dict)
    for n, p in preds.items():
        for g in groups:
            for s in seeds:
                ks = [k for k in keys if k[0] == s and (g == "全体" or band[k] == g)]
                mae[n][(g, s)] = float(np.mean([abs(float(p[k]["pred"]) - float(p[k]["z"])) for k in ks])) if ks else np.nan
                cov[n][(g, s)] = float(np.mean([float(p[k]["lo"]) <= float(p[k]["z"]) <= float(p[k]["hi"]) for k in ks])) if ks else np.nan
    out = {"定義": __doc__.strip(), "分け方": split, "基準": ref, "回の数": len(seeds),
           "答え合わせの数（回の平均）": {g: round(float(np.mean([sum(1 for k in keys if k[0] == s and (g == "全体" or band[k] == g)) for s in seeds])), 1) for g in groups},
           "MAE": {}, "80% 区間に入った割合（全体）": {}, "基準との差（基準 − run、正なら run のほうが小さい）": {}}
    for n in names:
        out["MAE"][n] = {g: {"平均": round(float(np.mean([mae[n][(g, s)] for s in seeds])), 3),
                             "標準偏差": round(float(np.std([mae[n][(g, s)] for s in seeds])), 3)} for g in groups}
        out["80% 区間に入った割合（全体）"][n] = round(float(np.mean([cov[n][("全体", s)] for s in seeds])), 3)
        if n != ref:
            out["基準との差（基準 − run、正なら run のほうが小さい）"][n] = {
                g: {"平均": round(float(np.mean(d)), 3), "標準偏差": round(float(np.std(d)), 3), "下がった回数": f"{int(sum(x > 0 for x in d))}/{len(d)}"}
                for g in groups for d in [[mae[ref][(g, s)] - mae[n][(g, s)] for s in seeds]]}
    if split == "spatial":
        st = json.loads((D / "plan_stats.json").read_text(encoding="utf-8"))["cover_both"]
        share = [st["250m"], st["500m"] - st["250m"], st["1000m"] - st["500m"], 1 - st["1000m"]]
        out["面積の割合（帯の順）"] = [round(x, 3) for x in share]
        out["面積で重み付けした MAE"] = {n: round(sum(w * out["MAE"][n][b[2]]["平均"] for w, b in zip(share, BANDS)), 3) for n in names}
    if split == "ward":
        wn = [w for w, _ in wards()]
        out["区ごとの MAE"] = {}
        for n, p in preds.items():
            e = defaultdict(list)
            for k in keys:
                e[wn[int(p[k]["fold"])]].append(abs(float(p[k]["pred"]) - float(p[k]["z"])))
            out["区ごとの MAE"][n] = {w: {"数": len(v), "MAE": round(float(np.mean(v)), 3)} for w, v in e.items()}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="spatial")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = compare(a.split, a.ref, a.runs)
    p = ROOT / a.out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    groups = list(out["答え合わせの数（回の平均）"])
    print(a.split, "数", out["答え合わせの数（回の平均）"])
    for n, v in out["MAE"].items():
        d = out["基準との差（基準 − run、正なら run のほうが小さい）"].get(n)
        print(f"{n:28s}", "  ".join(f"{g}:{v[g]['平均']:.2f}" + (f"({d[g]['平均']:+.2f},{d[g]['下がった回数']})" if d else "") for g in groups),
              "cov", out["80% 区間に入った割合（全体）"][n], "面積", out.get("面積で重み付けした MAE", {}).get(n, ""))


if __name__ == "__main__":
    main()
