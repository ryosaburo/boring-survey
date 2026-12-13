"""古い推定（data/derived/exp*_preds.csv）と新しいコードの推定（data/exp/<実験>/<run>/preds.csv）が同じかを確かめる。

使い方: uv run python experiments/lib/same_preds.py OLD.csv[:method] E01/kriging_city [--split spatial]
同じ (分け方, 回, 地点) の推定・区間の差の最大値と、そろった地点の数を出す。
"""
import argparse
import csv
import json

from common import PRED_DIR, ROOT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    a = ap.parse_args()
    path, _, method = a.old.partition(":")
    old = {}
    for r in csv.DictReader((ROOT / path).open(encoding="utf-8")):
        if method and r.get("method") != method:
            continue
        old[(r["kind"], r["seed"], r["site"])] = r
    new = {(r["split"], r["seed"], r["site"]): r for r in csv.DictReader((PRED_DIR / a.new / "preds.csv").open(encoding="utf-8"))}
    common_keys = [k for k in old if k in new]
    diff = {c: max(abs(float(old[k][c]) - float(new[k][c])) for k in common_keys) for c in ("pred", "lo", "hi", "z")}
    print(json.dumps({"古い": a.old, "新しい": a.new, "古い数": len(old), "そろった数": len(common_keys), "差の最大": diff}, ensure_ascii=False))


if __name__ == "__main__":
    main()
