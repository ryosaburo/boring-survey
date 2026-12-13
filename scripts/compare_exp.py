"""実験 1〜3 の結果を、同じ地点・同じ組・同じ距離の帯でそろえて比べる（場所と工事で分けた場合）。

使い方: uv run python scripts/compare_exp.py
入力:   data/derived/exp1_preds.csv、exp1_citytrain_preds.csv、exp2_{base,terrain}[_citytrain]_preds.csv
出力:   data/derived/compare_spatial.json

そろえ方:
  答え合わせの地点は、福岡市内で支持層に届いた地点（各回 709 地点）。組の割り当てはどの方法も同じ（exp_common.folds）。
  距離の帯は、どの方法でも「その回の学習の組にある福岡市内の地点（届いたもの）の中で一番近いもの」までの距離で決める
  （exp1_citytrain_preds.csv の dmin_km。周りの市町の地点を足しても帯が動かないようにするため）。
  各方法の MAE を回（seed）ごとに出し、5 回の平均と標準偏差を出す。基準（クリギング、福岡市内だけで学習）との差も
  回ごとに出し、平均と標準偏差と「5 回のうち下がった回数」を数える。
面積で重み付けした MAE: 帯ごとの MAE（5 回の平均）を、福岡市の面積のうちその帯に入る割合で重み付けして足す。
  割合は plan_stats.json の cover_both（福岡市の柱状図と KuniJiban の市内の地点からの距離。100 m 格子）の差。
  答え合わせの帯は学習の組の地点からの距離なので、面積の帯と定義が完全には同じでない（目安の値）。
"""
import csv
import json
from collections import defaultdict

import numpy as np

from exp_common import BANDS, D, band_of

METHODS = [
    ("全体の中央値", "exp1_citytrain_preds.csv", "median"),
    ("クリギング（市内だけで学習）", "exp1_citytrain_preds.csv", "kriging"),
    ("クリギング（周りも学習）", "exp1_preds.csv", "kriging"),
    ("LightGBM 近くの地点（市内だけ）", "exp2_base_citytrain_preds.csv", None),
    ("LightGBM 近くの地点（周りも）", "exp2_base_preds.csv", None),
    ("LightGBM ＋地形（市内だけ）", "exp2_terrain_citytrain_preds.csv", None),
    ("LightGBM ＋地形（周りも）", "exp2_terrain_preds.csv", None),
]
REF = "クリギング（市内だけで学習）"


def read(fn, method):
    out = {}
    for r in csv.DictReader((D / fn).open(encoding="utf-8")):
        if r["kind"] != "spatial" or (method and r.get("method") != method):
            continue
        out[(int(r["seed"]), r["site"])] = r
    return out


def main():
    band_src = read("exp1_citytrain_preds.csv", "kriging")
    band = {k: band_of(float(v["dmin_km"])) for k, v in band_src.items()}
    preds = {name: read(fn, m) for name, fn, m in METHODS}
    keys = [k for k, v in band_src.items() if v["reached"] == "1"]
    for name, p in preds.items():
        missing = [k for k in keys if k not in p]
        assert not missing, (name, len(missing))
    groups = ["全体"] + [b[2] for b in BANDS]
    mae = defaultdict(dict)  # mae[name][(group, seed)]
    for name, p in preds.items():
        for g in groups:
            for seed in range(5):
                e = [abs(float(p[k]["pred"]) - float(p[k]["z"])) for k in keys if k[0] == seed and (g == "全体" or band[k] == g)]
                mae[name][(g, seed)] = float(np.mean(e))
    n = {g: round(np.mean([sum(1 for k in keys if k[0] == s and (g == "全体" or band[k] == g)) for s in range(5)])) for g in groups}
    out = {"定義": __doc__.strip(), "答え合わせの数（5 回の平均）": n, "MAE": {}, "基準との差（基準 − 方法、正なら方法のほうが小さい）": {}}
    for name in preds:
        out["MAE"][name] = {g: {"平均": round(np.mean([mae[name][(g, s)] for s in range(5)]), 3),
                                "標準偏差": round(np.std([mae[name][(g, s)] for s in range(5)]), 3)} for g in groups}
        if name != REF:
            out["基準との差（基準 − 方法、正なら方法のほうが小さい）"][name] = {
                g: {"平均": round(np.mean(d), 3), "標準偏差": round(np.std(d), 3), "下がった回数": int(sum(x > 0 for x in d))}
                for g in groups for d in [[mae[REF][(g, s)] - mae[name][(g, s)] for s in range(5)]]}
    st = json.loads((D / "plan_stats.json").read_text(encoding="utf-8"))["cover_both"]
    share = [st["250m"], st["500m"] - st["250m"], st["1000m"] - st["500m"], 1 - st["1000m"]]
    out["面積の割合（帯の順）"] = [round(x, 3) for x in share]
    out["面積で重み付けした MAE"] = {name: round(sum(w * out["MAE"][name][b[2]]["平均"] for w, b in zip(share, BANDS)), 3) for name in preds}
    (D / "compare_spatial.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("数", n)
    for name in preds:
        print(f"{name:24s}", "  ".join(f"{g}:{out['MAE'][name][g]['平均']:.2f}" for g in groups))
    print("面積で重み付けした MAE", out["面積で重み付けした MAE"])
    for name, v in out["基準との差（基準 − 方法、正なら方法のほうが小さい）"].items():
        print(f"差 {name:22s}", "  ".join(f"{g}:{v[g]['平均']:+.2f}±{v[g]['標準偏差']:.2f}({v[g]['下がった回数']}/5)" for g in groups))


if __name__ == "__main__":
    main()
