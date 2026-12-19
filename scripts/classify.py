"""Step 1: 福岡市の柱状図 PDF を A/B/C に分類し、文字が読めるものから座標と調査位置を抜き出す。

使い方: python3 scripts/classify.py
入力:   data/raw/*.pdf, data/metadata.csv
出力:   data/derived/city_classify.csv
必要:   poppler-utils（pdftotext）

分類の定義（文字層の文字数は空白を除いて数える）:
  C: 文字層が 300 字未満。スキャン画像に免責文（約 100 字）だけが重ねてある
  A: 300 字以上で、基本語（KEYWORDS）のうち 3 語以上が文字層から取れ、
     かつ化けた文字（U+1000〜U+2FFF：日本語にない文字の範囲）が全体の 5% 未満
  B: 300 字以上だが A に当たらない（全体の文字化け、または様式の見出しだけ正しく中身が化けている）
座標: 文字層の「北緯 33ﾟ35'33"」「東経 130ﾟ23'28"」を度に直す（A だけ。測地系は PDF に書かれていないので未確定）
"""
import csv
import re
import subprocess
from pathlib import Path

from coord_check import min_sec_ok

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "derived" / "city_classify.csv"
KEYWORDS = ["柱状図", "ボーリング", "標準貫入", "孔口標高", "土質", "深度", "緯度", "経度"]
SCAN_MAX_CHARS = 300
GARBLED_MAX = 0.05
DEG = r"(\d{2,3})[ﾟ°º゜][^\d]{0,2}(\d{1,2})['’′][^\d]{0,2}(\d{1,2}(?:\.\d+)?)"


def text_of(pdf):
    r = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def dms(m):
    d, mi, s = float(m.group(1)), float(m.group(2)), float(m.group(3))
    if not min_sec_ok(mi, s):  # 「46' 4685"」のような小数点の抜けは使わない
        return None
    return round(d + mi / 60 + s / 3600, 7)


def coords(flat):
    lat = lon = None
    m = re.search(r"北緯" + DEG, flat) or re.search(r"緯" + DEG, flat)
    if m:
        lat = dms(m)
    m = re.search(r"東経" + DEG, flat) or re.search(r"経" + DEG, flat)
    if m:
        lon = dms(m)
    if lat and not 33.0 < lat < 34.2:
        lat = None
    if lon and not 129.8 < lon < 130.9:
        lon = None
    return (lat, lon) if lat and lon else (None, None)


def address(flat):
    m = re.search(r"調査位置(福岡市.{2,40}?)(?:北緯|緯|発注|調査期間|$)", flat)
    return m.group(1) if m else ""


def main():
    meta = {r["filename"]: r for r in csv.DictReader((ROOT / "data" / "metadata.csv").open(encoding="utf-8"))}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for fn, m in meta.items():
        t = text_of(RAW / fn)
        flat = re.sub(r"\s", "", t)
        kw = sum(k in flat for k in KEYWORDS)
        garbled = sum("\u1000" <= ch <= "\u2fff" for ch in flat) / max(len(flat), 1)
        if len(flat) < SCAN_MAX_CHARS:
            cls = "C"
        elif kw >= 3 and garbled < GARBLED_MAX:
            cls = "A"
        else:
            cls = "B"
        lat, lon = coords(flat) if cls == "A" else (None, None)
        rows.append({
            "filename": fn, "name": m["name"], "year": m["year"], "url": m["url"],
            "class": cls, "text_chars": len(flat), "keywords": kw, "garbled": round(garbled, 3),
            "lat": lat or "", "lon": lon or "", "address": address(flat) if cls == "A" else "",
        })
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n = {c: sum(r["class"] == c for r in rows) for c in "ABC"}
    nxy = sum(bool(r["lat"]) for r in rows)
    nad = sum(bool(r["address"]) for r in rows)
    print(f"{len(rows)} 件: A {n['A']} / B {n['B']} / C {n['C']}  座標あり {nxy}  調査位置あり {nad}")


if __name__ == "__main__":
    main()
