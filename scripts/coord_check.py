"""座標の妥当性チェック（分・秒が 60 未満か、福岡市内か）と、手入力の座標の読み込み。classify.py・export_release.py・build_db.py が使う。

福岡市の範囲は data/derived/base_fukuoka.geojson の properties.city が true の区（7 区）。
"""
import csv
import json
import re

# 「33°35′12.3″」「33度35分12.3秒」の分と秒。この形でない文字（10 進の度など）は判定しない
DMS = re.compile(r"\d{2,3}\s*[ﾟ°º゜度]\s*(\d+(?:\.\d+)?)\s*['’′分]\s*(?:(\d+(?:\.\d+)?)\s*(?:[\"”″秒]|''|’’|′′)?)?")


def min_sec_ok(minute, second):
    return 0 <= minute < 60 and 0 <= second < 60


def text_dms_ok(text):
    """書いてある緯度・経度の文字を調べる。True / False、度分秒の形でなければ None。"""
    m = DMS.search(text or "")
    if not m:
        return None
    return min_sec_ok(float(m.group(1)), float(m.group(2) or 0))


def combine(*results):
    """どれかが False なら False。判定できたものが 1 つも無ければ None。"""
    known = [r for r in results if r is not None]
    return all(known) if known else None


def load_city(path):
    """区ごとの多角形（外周と穴の輪のリスト）の一覧を返す。"""
    polys = []
    for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
        if not f["properties"].get("city"):
            continue
        g = f["geometry"]
        polys += g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    if not polys:
        raise ValueError(f"{path} に city = true の区が無い")
    return polys


def _in_ring(x, y, ring):
    inside = False
    for i in range(len(ring)):
        x1, y1 = ring[i - 1][:2]
        x2, y2 = ring[i][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def in_city(lat, lon, polys):
    """位置が無ければ None。"""
    if lat is None or lon is None:
        return None
    return any(sum(_in_ring(lon, lat, ring) for ring in poly) % 2 == 1 for poly in polys)


def load_manual(path):
    """db/coords_manual.csv → {PDF の ID（city_ なし）: (lat, lon)}。おかしい行があれば止める。"""
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for n, r in enumerate(csv.DictReader(fh), 2):
            where = f"{path.name} の {n} 行目"
            bid = r["borehole_id"].strip().removeprefix("city_")
            try:
                lat, lon = float(r["lat"]), float(r["lon"])
            except (TypeError, ValueError):
                raise ValueError(f"{where}: 緯度経度は 10 進の度で書く") from None
            if not (33.3 < lat < 34.0 and 130.0 < lon < 130.7):
                raise ValueError(f"{where}: 福岡市の周りの範囲の外（緯度と経度の取り違えなど） {lat}, {lon}")
            if not (r["reason"] or "").strip():
                raise ValueError(f"{where}: reason（どう調べたか）が空")
            if bid in out:
                raise ValueError(f"{where}: 同じ孔が 2 行ある {bid}")
            out[bid] = (lat, lon)
    return out
