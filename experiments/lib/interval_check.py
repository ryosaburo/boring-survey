"""80% 区間の当たり方を、距離の帯ごと・深さごとに数える（E08）。

使い方: uv run python experiments/lib/interval_check.py --split spatial --runs E08/conflog_spatial ... --out FILE
数えるもの: 福岡市内で支持層に届いた答え合わせの地点（全回）で、区間に本当の値が入った割合と区間の幅の平均（m）。
  帯は dmin_city_km、深さは本当の支持層の深さで 10 m 以下・10〜20 m・20 m 超に分ける。
"""
import argparse
import csv
import json

import numpy as np

from common import BANDS, PRED_DIR, ROOT, band_of


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="spatial")
    ap.add_argument("--runs", nargs="+")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = {"定義": __doc__.strip(), "分け方": a.split}
    for run in a.runs:
        R = [r for r in csv.DictReader((PRED_DIR / run / "preds.csv").open(encoding="utf-8")) if r["split"] == a.split and r["reached"] == "1"]
        z = np.array([float(r["z"]) for r in R])
        lo, hi = np.array([float(r["lo"]) for r in R]), np.array([float(r["hi"]) for r in R])
        ins, w = (lo <= z) & (z <= hi), hi - lo
        band = np.array([band_of(float(r["dmin_city_km"])) for r in R])
        g = {"全体": np.ones(len(R), bool)}
        g.update({b[2]: band == b[2] for b in BANDS})
        g.update({"深さ 10 m 以下": z <= 10, "深さ 10〜20 m": (z > 10) & (z <= 20), "深さ 20 m 超": z > 20})
        out[run] = {k: {"数": int(m.sum()), "入った割合": round(float(ins[m].mean()), 3), "幅の平均": round(float(w[m].mean()), 2)} for k, m in g.items()}
        print(run, {k: (v["入った割合"], v["幅の平均"]) for k, v in out[run].items()})
    if a.out:
        (ROOT / a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
