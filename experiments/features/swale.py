"""国土地理院「明治期の低湿地」（地理院タイル swale）から、地点ごとの特徴を作る（E19）。

使い方: uv run python experiments/features/swale.py
入力:   data/derived/sites.csv（位置のある地点）、experiments/lib/common.py の city_grid（地図の格子の点）
出力:   data/gsi/tiles/swale/15/<x>/<y>.png（取ったタイル。404 は空のファイル）
        data/derived/swale_features.csv（site 列と特徴の列）
出典:   https://cyberjapandata.gsi.go.jp/xyz/swale/{z}/{x}/{y}.png（明治中期以降の 2 万分 1 の地図の土地利用記号から抜き出した
        低湿地の区域）。凡例は https://cyberjapandata.gsi.go.jp/legend/lw_legend.pdf。
色と区分: 凡例の PDF の色見本を上から順に読んだ（2026-12-15）。名前は PDF の表の順に対応させた。
特徴（ズーム 15、1 画素はおよそ 4 m）:
  sw_at_<群>    地点の画素の群（1 / 0）。群は water（河川、湖沼、海面）、paddy（田・深田）、wet（泥地・泥炭地・湿地・ヨシ・茅・草地・荒地）、
                beach（干潟･砂浜・砂礫地・塩田）、どれでもない（低湿地の区域の外）
  sw_<群>_r100 / r300  地点から半径 100 m・300 m の円の中で、その群の画素の割合
  sw_any_r300   どれかの群の画素の割合（半径 300 m）
  sw_dist_any   一番近い低湿地の画素までの距離（m、半径 300 m の中に無ければ 300）
"""
import csv
import io
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from common import D  # noqa: E402

Z = 15
TILES = ROOT / "data" / "gsi" / "tiles" / "swale" / str(Z)
URL = "https://cyberjapandata.gsi.go.jp/xyz/swale/{z}/{x}/{y}.png"
UA = {"User-Agent": "boring-survey-downloader"}
LEGEND = {  # 凡例の PDF の順
    (254, 227, 200): "砂礫地", (254, 200, 200): "泥地", (228, 172, 123): "泥炭地", (200, 200, 228): "湿地",
    (209, 234, 255): "干潟･砂浜", (147, 200, 254): "河川、湖沼、海面", (251, 247, 176): "田（水田、陸田）", (225, 227, 118): "深田",
    (227, 227, 200): "塩田", (162, 222, 162): "草地", (173, 200, 147): "荒地", (119, 227, 201): "ヨシ（芦葦）", (173, 255, 173): "茅",
    (144, 73, 11): "堤防"}
GROUP = {"河川、湖沼、海面": "water", "田（水田、陸田）": "paddy", "深田": "paddy", "泥地": "wet", "泥炭地": "wet", "湿地": "wet",
         "ヨシ（芦葦）": "wet", "茅": "wet", "草地": "wet", "荒地": "wet", "干潟･砂浜": "beach", "砂礫地": "beach", "塩田": "beach"}
GROUPS = ["water", "paddy", "wet", "beach"]
CODE = {c: GROUPS.index(GROUP[n]) + 1 for c, n in LEGEND.items() if n in GROUP}  # 0 = 区域の外・堤防


def px(lat, lon):
    n = 2 ** Z * 256
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def get_tile(x, y, cache):
    if (x, y) in cache:
        return cache[(x, y)]
    p = TILES / str(x) / f"{y}.png"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            body = urllib.request.urlopen(urllib.request.Request(URL.format(z=Z, x=x, y=y), headers=UA), timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            body = b""
        p.write_bytes(body)
        time.sleep(0.05)
    body = p.read_bytes()
    if not body:
        arr = np.zeros((256, 256), np.int8)
    else:
        im = np.array(Image.open(io.BytesIO(body)).convert("RGBA"))
        arr = np.zeros((256, 256), np.int8)
        opaque = im[..., 3] > 128
        for c, code in CODE.items():
            arr[opaque & (im[..., 0] == c[0]) & (im[..., 1] == c[1]) & (im[..., 2] == c[2])] = code
    cache[(x, y)] = arr
    return arr


def features(lat, lon, cache):
    mpp = 156543.03392 * math.cos(math.radians(lat)) / 2 ** Z  # 1 画素の m
    R = int(math.ceil(300 / mpp))
    cx, cy = px(lat, lon)
    ix, iy = int(cx), int(cy)
    win = np.zeros((2 * R + 1, 2 * R + 1), np.int8)
    for tx in range((ix - R) // 256, (ix + R) // 256 + 1):
        for ty in range((iy - R) // 256, (iy + R) // 256 + 1):
            t = get_tile(tx, ty, cache)
            x0, y0 = tx * 256, ty * 256
            a0, a1 = max(x0, ix - R), min(x0 + 256, ix + R + 1)
            b0, b1 = max(y0, iy - R), min(y0 + 256, iy + R + 1)
            if a0 < a1 and b0 < b1:
                win[b0 - (iy - R):b1 - (iy - R), a0 - (ix - R):a1 - (ix - R)] = t[b0 - y0:b1 - y0, a0 - x0:a1 - x0]
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    dist = np.hypot(xx, yy) * mpp
    row = {}
    at = win[R, R]
    for gi, g in enumerate(GROUPS, 1):
        row[f"sw_at_{g}"] = int(at == gi)
    for r in (100, 300):
        m = dist <= r
        for gi, g in enumerate(GROUPS, 1):
            row[f"sw_{g}_r{r}"] = round(float((win[m] == gi).mean()), 4)
    m = dist <= 300
    row["sw_any_r300"] = round(float((win[m] > 0).mean()), 4)
    d = dist[(win > 0) & m]
    row["sw_dist_any"] = round(float(d.min()), 1) if len(d) else 300.0
    return row


def main():
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    cache = {}
    rows = []
    for i, s in enumerate(S):
        rows.append({"site": s["site"], **features(float(s["lat"]), float(s["lon"]), cache)})
        if i % 200 == 0:
            print(i, len(cache), flush=True)
    with (D / "swale_features.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    at = {g: sum(r[f"sw_at_{g}"] for r in rows) for g in GROUPS}
    print(len(rows), "地点。地点の画素の群:", at, "タイル", len(cache), "うち空", sum(1 for p in TILES.rglob("*.png") if p.stat().st_size == 0))


if __name__ == "__main__":
    main()
