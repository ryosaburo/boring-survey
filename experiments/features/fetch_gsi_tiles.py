"""地点のまわりの国土地理院のタイル（地形分類と 5 m 標高）を取ってくる（実験 3 の入力）。

使い方: uv run python experiments/features/fetch_gsi_tiles.py [--grid]   （先に scripts/build_dataset.py）
入力:   data/derived/sites.csv（位置のある地点すべて。福岡市の外の地点も含む）
        --grid を付けると、地図用の 250 m の格子の点（experiments/lib/common.py の city_grid）のまわりも取る
        （2026-12-14、推定の地図のために追加）
出力:   data/gsi/tiles/<layer>/<z>/<x>/<y>.<ext>（取ったタイルをそのまま保存。取得済みは飛ばす）
        data/gsi/SOURCE.txt

layer:
  experimental_landformclassification1  地形分類（自然地形）ベクトルタイル z14。地点を含むタイルと周りの 8 枚
  experimental_landformclassification2  地形分類（人工地形）ベクトルタイル z14。同上
  dem5a_png                              基盤地図情報 数値標高モデル 5 m（航空レーザ）z15。地点から半径 1 km を覆うタイル
出典: 国土地理院（地理院タイル）。https://maps.gsi.go.jp/development/ichiran.html
地形分類のコード対応表: https://www.gsi.go.jp/bousaichiri/bousaichiri41017.html（data/gsi/lfc_codes.json に保存）
"""
import csv
import datetime
import math
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "gsi"
UA = {"User-Agent": "boring-survey-downloader"}
URL = "https://cyberjapandata.gsi.go.jp/xyz/{layer}/{z}/{x}/{y}.{ext}"
LAYERS = [("experimental_landformclassification1", 14, "geojson", 0.0),
          ("experimental_landformclassification2", 14, "geojson", 0.0),
          ("dem5a_png", 15, "png", 1.0)]  # (名前, ズーム, 拡張子, 周りに取る半径 km)


def tile(lat, lon, z):
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def tiles_around(lat, lon, z, r_km):
    dlat = r_km / 110.95
    dlon = r_km / (111.32 * math.cos(math.radians(lat)))
    x0, y1 = tile(lat - dlat, lon - dlon, z)
    x1, y0 = tile(lat + dlat, lon + dlon, z)
    pad = 1 if r_km == 0 else 0  # 地形分類は境の近くのために周りの 8 枚も取る
    return {(x, y) for x in range(x0 - pad, x1 + pad + 1) for y in range(y0 - pad, y1 + pad + 1)}


def main():
    pts = [(float(r["lat"]), float(r["lon"])) for r in csv.DictReader((ROOT / "data" / "derived" / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    if "--grid" in sys.argv:
        sys.path.insert(0, str(ROOT / "experiments" / "lib"))
        from common import city_grid
        pts += [(la, lo) for la, lo, _ in city_grid()]
    n_new = n_404 = 0
    for layer, z, ext, r_km in LAYERS:
        need = set()
        for lat, lon in pts:
            need |= tiles_around(lat, lon, z, r_km)
        for x, y in sorted(need):
            dest = OUT / "tiles" / layer / str(z) / str(x) / f"{y}.{ext}"
            if dest.exists():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            body = b""
            for i in range(4):
                try:
                    body = urllib.request.urlopen(urllib.request.Request(URL.format(layer=layer, z=z, x=x, y=y, ext=ext), headers=UA), timeout=30).read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 404:  # 海の上などでデータが無いタイル。空のファイルで印を付ける
                        n_404 += 1
                        break
                    time.sleep(2 * (i + 1))
                except Exception:
                    time.sleep(2 * (i + 1))
            dest.write_bytes(body)
            n_new += 1
            time.sleep(0.1)
        print(layer, "タイル", len(need), flush=True)
    (OUT / "SOURCE.txt").write_text(
        "出典: 国土地理院 地理院タイル（地形分類（自然地形）・地形分類（人工地形）・数値標高モデル 5 m（dem5a））\n"
        "https://maps.gsi.go.jp/development/ichiran.html\n"
        "地形分類のコード対応表: https://www.gsi.go.jp/bousaichiri/bousaichiri41017.html\n"
        f"取得日: {datetime.date.today().isoformat()}\n", encoding="utf-8")
    print("新しく取ったタイル", n_new, "うちデータ無し（404）", n_404)


if __name__ == "__main__":
    main()
