"""推定と交差検証の結果を地図で見るページを作る。

使い方: uv run python experiments/reports/make_map_page.py   （先に experiments/reports/predict_map.py）
入力:   data/derived/map_grid.csv、data/derived/sites.csv、data/exp/E08/conflog_spatial/preds.csv、
        data/exp/E01/kriging_city/preds.csv、data/gsj/strata_2013.csv、data/derived/base_fukuoka.geojson、
        data/gsi/tiles/dem5a_png/15（陰影の下地）、experiments/reports/compare_all_spatial.json
出力:   data/artifacts/map/{index.html, data.json, shade.webp}、experiments/reports/map_page_numbers.json（ページに載せた数の定義と値）

図の主張: 今のいちばんの推定で、福岡市の支持層（N 値 50 以上が初めて出る深さ）の深さを 250 m の格子で描き、
  交差検証で地点ごとの誤差がどこで大きいかを同じ地図に重ねる。
図が数えるもの:
  格子の色  推定の深さ（m）、または 80% 区間の幅（m）。1 つの格子の点につき 1 つ。
  地点の色  実測の深さ（m）／場所と工事で分けた交差検証（5 回）の誤差の絶対値の平均（m）／
            クリギングの誤差 − 今のいちばんの誤差（m、正なら今のいちばんのほうが小さい）。1 つのボーリングにつき 1 つ。
"""
import csv
import io
import json
import math
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data" / "derived"
OUT = ROOT / "data" / "artifacts" / "map"
FAR_KM = 2.0  # これより遠い格子は「交差検証でほとんど確かめていない」として薄く描く


def site_table():
    S = {r["site"]: r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8"))}
    acc = defaultdict(lambda: defaultdict(list))
    for run, key in (("E08/conflog_spatial", "b"), ("E01/kriging_city", "k")):
        for r in csv.DictReader((ROOT / "data" / "exp" / run / "preds.csv").open(encoding="utf-8")):
            if r["split"] != "spatial":
                continue
            a = acc[r["site"]]
            p, z = float(r["pred"]), float(r["z"])
            a[key + "p"].append(p)
            a[key + "e"].append(abs(p - z))
            a[key + "in"].append(float(r["lo"]) <= z <= float(r["hi"]))
            a["z"], a["reached"] = z, r["reached"] == "1"
    out = []
    for site, a in acc.items():
        s = S[site]
        out.append({"lat": round(float(s["lat"]), 5), "lon": round(float(s["lon"]), 5), "name": s["name"], "year": s["survey_year"],
                    "z": a["z"], "r": int(a["reached"]), "bp": round(np.mean(a["bp"]), 2), "kp": round(np.mean(a["kp"]), 2),
                    "be": round(np.mean(a["be"]), 2) if a["reached"] else None, "ke": round(np.mean(a["ke"]), 2) if a["reached"] else None,
                    "bin": round(np.mean(a["bin"]), 2) if a["reached"] else None})
    return out


def hillshade():
    """取得済みの 5 m 標高のタイル（z15）を 1/8 に縮めて並べ、陰影の画像にする。無いところは透明。"""
    T = ROOT / "data" / "gsi" / "tiles" / "dem5a_png" / "15"
    tiles = [(int(p.parent.name), int(p.stem), p) for p in T.glob("*/*.png") if p.stat().st_size > 0]
    xs, ys = [t[0] for t in tiles], [t[1] for t in tiles]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    s = 32
    Hm = np.full(((y1 - y0 + 1) * s, (x1 - x0 + 1) * s), np.nan)
    for x, y, p in tiles:
        a = np.asarray(Image.open(p).convert("RGB")).astype(np.int64)
        v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
        h = np.where(v < 2 ** 23, v * 0.01, (v - 2 ** 24) * 0.01)
        h[v == 2 ** 23] = np.nan
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            h = np.nanmean(h.reshape(s, 8, s, 8), axis=(1, 3))
        Hm[(y - y0) * s:(y - y0 + 1) * s, (x - x0) * s:(x - x0 + 1) * s] = h
    px = 40075016 * math.cos(math.radians(33.6)) / 2 ** 15 / s  # 1 画素の大きさ（m）
    f = np.where(np.isfinite(Hm), Hm, 0)
    gy, gx = np.gradient(f, px)
    az, alt = math.radians(315), math.radians(45)
    slope = np.arctan(np.hypot(gx, gy) * 2)
    aspect = np.arctan2(-gx, gy)
    shade = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    g = np.clip(shade, 0, 1)
    rgba = np.zeros(Hm.shape + (4,), np.uint8)
    rgba[..., 0:3] = (60 + 195 * g)[..., None].astype(np.uint8)
    rgba[..., 3] = np.where(np.isfinite(Hm), np.clip((1 - g) * 200 + 25, 0, 255), 0).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, "WEBP", quality=70)

    def ll(x, y):
        n = 2 ** 15
        return [math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))), x / n * 360 - 180]
    return buf.getvalue(), [ll(x0, y1 + 1), ll(x1 + 1, y0)]


def main():
    grid = list(csv.DictReader((D / "map_grid.csv").open(encoding="utf-8")))
    G = [[float(g["lat"]), float(g["lon"]), float(g["pred"]), float(g["lo"]), float(g["hi"]), float(g["dmin_city_km"]), g["ward"], g["landform"]]
         for g in grid]
    sites = site_table()
    gsj = [[round(float(r["lat"]), 5), round(float(r["lon"]), 5)] for r in csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8"))]
    base = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    c = json.loads((ROOT / "experiments" / "reports" / "compare_all_spatial.json").read_text(encoding="utf-8"))
    best, ref = c["MAE"]["E08/conflog_spatial"], c["MAE"]["E01/kriging_city"]
    bands = [[b, ref[b]["平均"], best[b]["平均"], c["答え合わせの数（回の平均）"][b]] for b in best]
    dcv = np.array([float(r["dmin_city_km"]) for r in csv.DictReader((ROOT / "data" / "exp" / "E08" / "conflog_spatial" / "preds.csv").open(encoding="utf-8"))
                    if r["split"] == "spatial" and r["reached"] == "1"])
    reached = [s for s in sites if s["r"]]
    by_lf = defaultdict(list)
    for g in G:
        by_lf["地形分類なし" if g[7] == "none" else g[7]].append(g[2])
    lf_med = {k: [round(float(np.median(v)), 1), len(v)] for k, v in sorted(by_lf.items(), key=lambda x: -np.median(x[1])) if len(v) >= 30}
    nums = {
        "格子の点（推定した点）": len(G),
        "格子の推定の深さ 中央値（m）": round(float(np.median([g[2] for g in G])), 1),
        "格子の推定の深さ 90% 点（m）": round(float(np.quantile([g[2] for g in G], 0.9)), 1),
        f"市内の届いた地点から {FAR_KM:.0f} km より遠い格子の割合": round(float(np.mean([g[5] > FAR_KM for g in G])), 3),
        f"交差検証の答え合わせの地点のうち {FAR_KM:.0f} km より遠い割合（5 回の全推定）": round(float((dcv > FAR_KM).mean()), 3),
        "地図の地点（市内、交差検証で推定した地点）": len(sites),
        "うち支持層に届いた地点": len(reached),
        "クリギングより誤差が小さかった地点の割合（届いた地点、5 回の平均の誤差で比べる）": round(float(np.mean([s["be"] < s["ke"] for s in reached])), 3),
        "MAE（m、場所と工事で分けた交差検証 5 回の平均）": {"クリギング": ref["全体"]["平均"], "今のいちばん": best["全体"]["平均"]},
        "80% 区間に入った割合": c["80% 区間に入った割合（全体）"]["E08/conflog_spatial"],
        "産総研の孔": len(gsj),
        "地形分類（自然地形）ごとの格子の推定の深さ（中央値 m、格子 30 点以上の分類）": lf_med,
    }
    (ROOT / "experiments" / "reports" / "map_page_numbers.json").write_text(json.dumps({"定義": __doc__.strip(), "値": nums}, ensure_ascii=False, indent=1), encoding="utf-8")
    img, bounds = hillshade()
    data = {"grid": G, "sites": sites, "gsj": gsj, "base": base, "bands": bands, "bounds": bounds, "far": FAR_KM, "n": nums}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "shade.webp").write_bytes(img)
    (OUT / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "index.html").write_text((Path(__file__).with_name("map_page.html")).read_text(encoding="utf-8"), encoding="utf-8")
    print(json.dumps(nums, ensure_ascii=False, indent=1))
    print("bytes", (OUT / "index.html").stat().st_size)


if __name__ == "__main__":
    main()
