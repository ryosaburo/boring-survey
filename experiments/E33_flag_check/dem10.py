"""10 m 標高（dem、地理院の 1/25,000 地形図の等高線から作った古い標高、z14 の txt タイル）を地点ごとに引く。
タイルは data/gsi/tiles/dem10b_txt/14/x/y.txt に保存して使い回す。"""
import math
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

T = Path(__file__).resolve().parents[2] / "data/gsi/tiles/dem10b_txt/14"
URL = "https://cyberjapandata.gsi.go.jp/xyz/dem/14/{}/{}.txt"


@lru_cache(maxsize=None)
def tile(x, y):
    p = T / str(x) / f"{y}.txt"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            t = urllib.request.urlopen(urllib.request.Request(URL.format(x, y), headers={"User-Agent": "boring-survey-downloader"}), timeout=20).read().decode()
        except Exception:
            t = ""
        p.write_text(t)
        time.sleep(0.2)
    t = p.read_text().strip()
    if not t:
        return None
    return np.array([[np.nan if v == "e" else float(v) for v in l.split(",")] for l in t.splitlines()])


def dem10(lat, lon):
    n = 2 ** 14
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    a = tile(int(x), int(y))
    if a is None:
        return float("nan")
    return float(a[min(255, int((y % 1) * 256)), min(255, int((x % 1) * 256))])
