"""地点ごとに、N 値がしきい値（10・20・30・50）以上に初めてなった深さと、支持層の下に柔らかい層があるかを表にする（E12・E13）。

使い方: uv run python experiments/features/spt_depths.py
入力:   data/artifacts/福岡市地質データ_*/boreholes.json（福岡市の柱状図の N 値）、data/derived/kuni_spt.csv（KuniJiban の合計打撃回数）
出力:   data/derived/spt_depths.csv
列:
  n<T>_depth   N 値が T 以上になった最初の試験の開始深度（m）。届かなければ空
  max_spt_m    一番深い試験の深度（m）
  soft_below50 N 値 50 以上が初めて出たあと、それより深い試験で N 値 30 未満が出たら 1（支持層の下に柔らかい層）
  n50c3_depth  N 値 50 以上で、その下 3 m 以内（深さ d < t ≤ d + 3）の試験もすべて N 値 50 以上である最初の試験の深度（m）。
               下 3 m 以内に試験が無い（孔がそこで終わる）ときも数える。無ければ空（E14 の別の定義。薄い硬い層を支持層と数えない）
N 値の定義は scripts/build_dataset.py と同じ（KuniJiban は合計打撃回数、福岡市は読み取った N 値）。
この表の値は「近くの学習の地点」の特徴にだけ使い、答え合わせの地点自身の値は使わない（gbm.py の pool の規則）。
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data" / "derived"
TH = (10, 20, 30, 50)


def row(site, spt):
    s = sorted((d, n) for d, n in spt if d is not None and n is not None)
    out = {"site": site, "max_spt_m": s[-1][0] if s else ""}
    for t in TH:
        out[f"n{t}_depth"] = next((d for d, n in s if n >= t), "")
    out["n50c3_depth"] = next((d for d, n in s if n >= 50 and all(n2 >= 50 for d2, n2 in s if d < d2 <= d + 3)), "")
    d50 = out["n50_depth"]
    out["soft_below50"] = int(d50 != "" and any(d > d50 and n < 30 for d, n in s)) if s else ""
    return out


def main():
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    rows = [row("city_" + b["id"], [(x.get("depth_m"), x.get("n_value")) for x in b["spt"]]) for b in json.loads(rel.read_text(encoding="utf-8"))]
    k = {}
    for r in csv.DictReader((D / "kuni_spt.csv").open(encoding="utf-8")):
        k.setdefault(r["site"], []).append((float(r["depth_m"]) if r["depth_m"] else None, float(r["blows"]) if r["blows"] else None))
    rows += [row(s, v) for s, v in sorted(k.items())]
    with (D / "spt_depths.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "地点 →", D / "spt_depths.csv")


if __name__ == "__main__":
    main()
