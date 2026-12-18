"""E40：孔ごとの N 値の深さ方向の形（決まった深さでの N 値）を表にする。近い孔の特徴（gbm2 の prof）に使う。

使い方: uv run python experiments/features/spt_profile.py
入力:   福岡市の boreholes.json、data/derived/kuni_spt.csv、広い範囲の XML（spt_depths.py・spt_depths_wide.py と同じ読み方）
出力:   data/derived/spt_profile.csv（site と下の列）
列:
  p<d>     深さ d m（2, 4, 6, 9, 12, 15, 20, 25, 30, 40）での N 値（50 で切る）。d から 1.5 m 以内で一番近い試験の値。
           孔が d より浅く終わり、最後の試験が 50 以上なら 50（固い層で止めたとみなす）、そうでなければ空。
  soft10   深さ 20 m までの試験のうち N 値 10 未満の数 × 1 m（軟らかい層の厚さの目安）
  meanN10  深さ 10 m までの試験の N 値の平均（50 で切る）
この表の値は「近くの学習の地点」の特徴にだけ使い、答え合わせの地点自身の値は使わない（gbm2 の pool の規則）。
"""
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build_dataset as bd  # noqa: E402

D = ROOT / "data/derived"
DEP = (2, 4, 6, 9, 12, 15, 20, 25, 30, 40)


def row(site, spt):
    s = sorted((d, min(n, 50)) for d, n in spt if d is not None and n is not None)
    out = {"site": site}
    if not s:
        return out
    d = np.array([a for a, _ in s])
    n = np.array([b for _, b in s])
    for t in DEP:
        j = np.abs(d - t).argmin()
        if abs(d[j] - t) <= 1.5:
            out[f"p{t}"] = float(n[j])
        elif t > d.max() and n[-1] >= 50:
            out[f"p{t}"] = 50.0
        else:
            out[f"p{t}"] = ""
    out["soft10"] = float(((n < 10) & (d <= 20)).sum())
    out["meanN10"] = round(float(n[d <= 10].mean()), 2) if (d <= 10).any() else ""
    return out


def main():
    rel = sorted((ROOT / "data/artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    rows = [row("city_" + b["id"], [(x.get("depth_m"), x.get("n_value")) for x in b["spt"]]) for b in json.loads(rel.read_text(encoding="utf-8"))]
    k = {}
    for r in csv.DictReader((D / "kuni_spt.csv").open(encoding="utf-8")):
        k.setdefault(r["site"], []).append((float(r["depth_m"]) if r["depth_m"] else None, float(r["blows"]) if r["blows"] else None))
    rows += [row(s, v) for s, v in sorted(k.items())]
    X = ROOT / "data/kunijiban_wide/xml/boring"
    for r in csv.DictReader((D / "sites_wide.csv").open(encoding="utf-8")):
        f = X / (r["site"].removeprefix("kuniw_") + ".xml")
        if not f.exists():
            continue
        t = open(f, "rb").read().decode("cp932", errors="replace")
        spt = [(bd.fnum(bd.g(b, "標準貫入試験_開始深度")), bd.fnum(bd.g(b, "標準貫入試験_合計打撃回数")))
               for b in re.findall(r"<標準貫入試験>(.*?)</標準貫入試験>", t, re.S)]
        rows.append(row(r["site"], spt))
    cols = ["site"] + [f"p{t}" for t in DEP] + ["soft10", "meanN10"]
    with (D / "spt_profile.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, cols, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "地点")


if __name__ == "__main__":
    main()
