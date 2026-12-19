"""福岡市の柱状図の位置をそろえる（地図用）。

使い方: python3 scripts/geocode_city.py   （先に scripts/classify.py）
入力:   data/derived/city_classify.csv
出力:   data/derived/city_points.csv（lat, lon, loc_source を足したもの）

loc_source:
  pdf_text     PDF の文字層に書かれた北緯・東経（測地系は未確定）
  address_gsi  調査位置の住所を国土地理院の住所検索で引いた点（町丁目の代表点なので数百 m ずれうる）
  （空）       位置不明。B・C 系統は文字層がないので、読み取り（OCR・画像認識）の後に埋める
"""
import csv
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "derived" / "city_classify.csv"
OUT = ROOT / "data" / "derived" / "city_points.csv"
CACHE = ROOT / "data" / "derived" / "address_geocode.json"
GSI = "https://msearch.gsi.go.jp/address-search/AddressSearch?q="
UA = {"User-Agent": "boring-survey-downloader"}


def clean(addr):
    a = re.split(r"[、，,（(]", addr)[0]
    a = re.sub(r"(地内|地先|付近|周辺)$", "", a)
    return a


def search(q):
    req = urllib.request.Request(GSI + urllib.parse.quote(q), headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read())
    for f in res:
        if "福岡市" in f["properties"]["title"]:
            lon, lat = f["geometry"]["coordinates"]
            return {"lat": lat, "lon": lon, "title": f["properties"]["title"]}
    return None


def main():
    rows = list(csv.DictReader(SRC.open(encoding="utf-8")))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    for r in rows:
        r["loc_source"] = "pdf_text" if r["lat"] else ""
        if r["lat"] or not r["address"]:
            continue
        q = clean(r["address"])
        if q not in cache:
            cache[q] = search(q)
            time.sleep(0.5)
        hit = cache[q]
        if hit:
            r["lat"], r["lon"], r["loc_source"] = round(hit["lat"], 6), round(hit["lon"], 6), "address_gsi"
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n = {s: sum(r["loc_source"] == s for r in rows) for s in ("pdf_text", "address_gsi", "")}
    print(f"{len(rows)} 件: PDF の座標 {n['pdf_text']} / 住所から {n['address_gsi']} / 位置不明 {n['']}")


if __name__ == "__main__":
    main()
