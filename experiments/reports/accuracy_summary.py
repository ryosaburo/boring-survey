"""今のいちばん（E08/conflog_spatial）とクリギング（E01/kriging_city）の誤差を、使う人の目線の数にする。

使い方: uv run python experiments/reports/accuracy_summary.py
入力:   data/exp/<run>/preds.csv（場所と工事で分けた交差検証 spatial、5 回の全推定。支持層に届いた市内の地点）
出力:   experiments/reports/accuracy_summary.json
数えるもの（推定 1 つにつき 1 つ、5 回 × 709 地点 = 3,545 個）:
  実測の深さの中央値、誤差の絶対値の中央値と 90% 点、誤差が ±2 m・±5 m 以内の割合、実測の深さ帯（≤10、10〜20、>20 m）ごとの MAE。
  比べる相手として、実測の深さの全体の中央値をどこでも答える場合（「何も見ない」）の MAE も出す。
"""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUNS = {"今のいちばん": "E08/conflog_spatial", "クリギング": "E01/kriging_city"}


def main():
    out = {"定義": __doc__.strip()}
    for name, run in RUNS.items():
        r = [x for x in csv.DictReader((ROOT / "data" / "exp" / run / "preds.csv").open(encoding="utf-8")) if x["split"] == "spatial" and x["reached"] == "1"]
        z = np.array([float(x["z"]) for x in r])
        e = np.abs(np.array([float(x["pred"]) for x in r]) - z)
        o = {"推定の数": len(r), "実測の深さの中央値": round(float(np.median(z)), 2), "MAE": round(float(e.mean()), 2),
             "誤差の中央値": round(float(np.median(e)), 2), "誤差の 90% 点": round(float(np.quantile(e, 0.9)), 2),
             "±2 m 以内の割合": round(float((e <= 2).mean()), 3), "±5 m 以内の割合": round(float((e <= 5).mean()), 3),
             "何も見ない場合の MAE（全体の中央値を答える）": round(float(np.abs(z - np.median(z)).mean()), 2)}
        for lo, hi, lab in ((0, 10, "≤10 m"), (10, 20, "10〜20 m"), (20, 1e9, ">20 m")):
            m = (z > lo) & (z <= hi) if lo else z <= hi
            o[f"実測 {lab} の MAE（数）"] = [round(float(e[m].mean()), 2), int(m.sum())]
        out[name] = o
    (ROOT / "experiments" / "reports" / "accuracy_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
