"""E37：地点と地図の格子のまわりの空中写真のタイル（地理院タイル、z16）を取る。

使い方: uv run python experiments/E37_aerial/fetch.py
取るもの: 4 つの時期の写真  seamlessphoto（今）、gazo1（1974〜78 年）、ort_old10（1961〜69 年）、ort_USA10（1945〜50 年）
        地点（sites.csv の use=1、sites_wide.csv の use=1）と、福岡市の 250 m の格子（common.city_grid）のそれぞれで、
        その点を含むタイルと周りの 8 枚（3 × 3）。
保存: data/gsi/tiles/<時期>/16/<x>/<y>.img（取れなかったタイルは 0 バイト）。取得の数は results/fetch.json。
出典: 地理院タイル（国土地理院）。4 本の並列、1 本ごとに 0.1 秒あける。
"""
import csv
import json
import math
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from common import city_grid  # noqa: E402

LAYERS = {"seamlessphoto": "jpg", "gazo1": "jpg", "ort_old10": "png", "ort_USA10": "png"}
Z = 16
T = ROOT / "data/gsi/tiles"


def txy(lat, lon, z=Z):
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n


def points():
    P = [(float(r["lat"]), float(r["lon"])) for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8")) if r["use"] == "1"]
    P += [(float(r["lat"]), float(r["lon"])) for r in csv.DictReader((ROOT / "data/derived/sites_wide.csv").open(encoding="utf-8")) if r.get("use") == "1"]
    P += [(a, b) for a, b, _ in city_grid(0.25)]
    return P


def get(job):
    layer, x, y = job
    p = T / layer / str(Z) / str(x) / f"{y}.img"
    if p.exists():
        return "cached"
    p.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://cyberjapandata.gsi.go.jp/xyz/{layer}/{Z}/{x}/{y}.{LAYERS[layer]}"
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "boring-survey-downloader"}), timeout=30).read()
            p.write_bytes(b)
            time.sleep(0.1)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                p.write_bytes(b"")
                return "missing"
        except Exception:
            time.sleep(2 * (i + 1))
    return "fail"


def main():
    tiles = set()
    for lat, lon in points():
        x, y = txy(lat, lon)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tiles.add((int(x) + dx, int(y) + dy))
    jobs = [(L, x, y) for L in LAYERS for x, y in sorted(tiles)]
    from collections import Counter
    c = Counter()
    with ThreadPoolExecutor(4) as ex:
        for i, r in enumerate(ex.map(get, jobs)):
            c[r] += 1
            if i % 2000 == 0:
                print(i, len(jobs), dict(c), flush=True)
    (Path(__file__).parent / "results").mkdir(exist_ok=True)
    (Path(__file__).parent / "results/fetch.json").write_text(json.dumps({"タイル": len(tiles), "取得": dict(c)}, ensure_ascii=False, indent=1))
    print(dict(c))


if __name__ == "__main__":
    main()
