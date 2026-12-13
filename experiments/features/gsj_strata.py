"""産総研「福岡平野の第四系の地下地質構造と警固断層」（木村ほか 2013、海陸シームレス地質情報集 S-3）の付録 1
（モデル作成に利用したボーリングデータリスト、data/gsj/GSJ_DGM_S3_2013_05_b.pdf）を CSV にする。

使い方: uv run python experiments/features/gsj_strata.py
出力:   data/gsj/strata_2013.csv（1 行 = 1 孔。各層の基底面標高（m）とコード（0: ちょうど、-1: それより深い））
        data/derived/gsj_strata_check.json（福岡市の柱状図と 30 m 以内で重なる孔での、支持層の深さとの比べ）
ライセンス: 政府標準利用規約 第 2.0 版（出典を書けば使える）。
比べ方: 福岡市の柱状図で支持層に届いた地点ごとに、30 m 以内で一番近い産総研の孔を取り、
  「孔口標高 − 層の基底面標高」を深さにして、支持層の深さ（n50_depth_m）との差の中央値を層ごとに出す。
  層の基底がコード -1（孔底より深い）の孔は除く。孔口標高は産総研の値を使う。
"""
import csv
import json
import math
import re

import pdfplumber

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D, ROOT  # noqa: E402

LAYERS = ["盛土", "沖積層", "大坪砂礫層", "阿蘇4火砕流", "須崎層", "須崎層上部層", "須崎層下部層", "仲原礫層", "第三系堆積岩", "花崗岩"]
# 数字は右寄せなので、語の右端（x1）で列を決める。境目は 1 ページ目の見出しの位置から決めた。
EDGES = [405, 432, 460, 487, 515, 542, 570, 597, 625, 652, 680, 707, 735, 762, 790, 817, 850, 885, 922, 955]
NUM = re.compile(r"^-?\d+(\.\d+)?$")


def parse():
    out = []
    pdf = pdfplumber.open(ROOT / "data" / "gsj" / "GSJ_DGM_S3_2013_05_b.pdf")
    for pg in pdf.pages:
        ws = pg.extract_words(x_tolerance=1.5)
        for head in [w for w in ws if w["text"].startswith("GSFK")]:
            row = sorted([w for w in ws if abs(w["top"] - head["top"]) < 2], key=lambda w: w["x0"])
            r = {"id": head["text"]}
            nums = [w for w in row if w["x0"] > 100 and w["x1"] <= 375]
            vals = [w["text"] for w in nums if NUM.match(w["text"])]
            r["lon"], r["lat"] = float(vals[0]), float(vals[1])
            r["elev_top"] = float(vals[4])
            r["elev_fix"] = " ".join(w["text"] for w in nums if not NUM.match(w["text"]))
            r["elev_bottom"], r["length_m"] = float(vals[5]), float(vals[6])
            cells = {}
            for w in row:
                t = w["text"]
                m = re.match(r"^(-?\d)(F\d\d)$", t)  # コードと出典がくっついた語
                if m:
                    cells.setdefault(len(EDGES) - 1, m.group(1))
                    r["source"] = m.group(2)
                    continue
                if t.startswith("F0") and w["x0"] > 940:
                    r["source"] = t
                    continue
                if w["x0"] > 970:
                    r["note"] = (r.get("note", "") + " " + t).strip()
                    continue
                if w["x1"] <= 375 or not NUM.match(t):
                    continue
                i = next((k for k, e in enumerate(EDGES) if w["x1"] <= e), None)
                if i is not None:
                    cells[i] = t
            for k, name in enumerate(LAYERS):
                r[name] = cells.get(2 * k, "")
                r[name + "_code"] = cells.get(2 * k + 1, "")
            out.append(r)
    return out


def main():
    rows = parse()
    cols = list(rows[0].keys()) + ["source", "note"]
    cols = list(dict.fromkeys(cols))
    with (ROOT / "data" / "gsj" / "strata_2013.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    # 層の順に深くなっているか（上の層の基底 ≥ 下の層の基底）の確かめ
    order_bad = 0
    for r in rows:
        v = [float(r[n]) for n in LAYERS[:8] if r[n] != "" and n not in ("須崎層上部層", "須崎層下部層")]
        order_bad += any(a < b - 0.01 for a, b in zip(v, v[1:]))
    src = {}
    for r in rows:
        src[r.get("source", "")] = src.get(r.get("source", ""), 0) + 1
    # 福岡市の柱状図との比べ
    sites = [s for s in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if s["src"] == "city" and s["use"] == "1" and s["n50_reached"] == "1"]
    lat0 = 33.6
    kx, ky = 111.32 * math.cos(math.radians(lat0)), 110.95
    pairs = []
    for s in sites:
        la, lo = float(s["lat"]), float(s["lon"])
        best = min(rows, key=lambda r: (kx * (r["lon"] - lo)) ** 2 + (ky * (r["lat"] - la)) ** 2)
        d = math.hypot(kx * (best["lon"] - lo), ky * (best["lat"] - la)) * 1000
        if d <= 30:
            pairs.append((s, best, d))
    from shapely.geometry import Point, shape
    G = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    city = [shape(f["geometry"]) for f in G["features"] if f["properties"].get("city")]
    allsites = [s for s in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if s["use"] == "1"]
    incity = [r for r in rows if any(g.contains(Point(r["lon"], r["lat"])) for g in city)]
    def near(r):
        return min(math.hypot(kx * (float(s["lon"]) - r["lon"]), ky * (float(s["lat"]) - r["lat"])) for s in allsites) * 1000
    dn = [near(r) for r in incity]
    cover = {"福岡市の区の中の孔": len(incity),
             "うち今のデータ（市の柱状図と KuniJiban、使う地点）から 250 m より遠い": sum(d > 250 for d in dn),
             "うち 500 m より遠い": sum(d > 500 for d in dn),
             "基盤岩（第三系か花崗岩）の上面に届いた孔（区の中）": sum(any(r[n] != "" and r[n + "_code"] == "0" for n in ("第三系堆積岩", "花崗岩")) for r in incity)}
    comp = {}
    for name in ["沖積層", "大坪砂礫層", "阿蘇4火砕流", "須崎層", "仲原礫層", "第三系堆積岩", "花崗岩"]:
        diffs = []
        for s, g, d in pairs:
            if g[name] != "" and g[name + "_code"] == "0":
                diffs.append(float(s["n50_depth_m"]) - (g["elev_top"] - float(g[name])))
        if diffs:
            diffs.sort()
            comp[name] = {"孔の数": len(diffs), "支持層の深さ − 層の基底の深さ の中央値（m）": round(diffs[len(diffs) // 2], 2),
                          "差の絶対値の中央値（m）": round(sorted(abs(x) for x in diffs)[len(diffs) // 2], 2),
                          "差が 2 m 以内の割合": round(sum(abs(x) <= 2 for x in diffs) / len(diffs), 3)}
    out = {"定義": __doc__.strip(), "孔の数": len(rows), "出典ごとの数": src, "層の順が逆の孔": order_bad,
           "福岡市の柱状図（支持層に届いた地点）": len(sites), "30 m 以内に産総研の孔がある地点": len(pairs),
           "うち 5 m 以内": sum(d <= 5 for _, _, d in pairs), "層ごとの比べ": comp, "福岡市の中の分布": cover}
    (D / "gsj_strata_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
