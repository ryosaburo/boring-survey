"""まだ読んでいない柱状図を画像にし、読み手（Claude Code のサブエージェント）ごとの組に分ける。

使い方: python3 scripts/make_read_queue.py [--per 5]
入力:   data/derived/city_classify.csv, data/raw/*.pdf, data/derived/claude_extract/*.json（読み終えたもの）
出力:
  data/derived/page_img/<先頭8字>-<頁>.png   300 dpi（全ページ）
  data/derived/read_queue.csv                file, class, group, images（; 区切り）
順番: B・C を先、A を後。同じ系統の中はファイル名順。1 組 = --per 件（既定 5）。
"""
import argparse
import csv
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DER = ROOT / "data" / "derived"
IMG = DER / "page_img"


def render(fn):
    stem = fn[:8]
    if not list(IMG.glob(f"{stem}-*.png")):
        subprocess.run(["pdftoppm", "-r", "300", "-png", str(ROOT / "data" / "raw" / fn), str(IMG / stem)],
                       check=True, capture_output=True)
    return sorted(str(p) for p in IMG.glob(f"{stem}-*.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=5)
    a = ap.parse_args()
    IMG.mkdir(exist_ok=True)
    done = {p.stem for p in (DER / "claude_extract").glob("*.json")}
    rows = [r for r in csv.DictReader((DER / "city_classify.csv").open(encoding="utf-8")) if r["filename"][:8] not in done]
    rows.sort(key=lambda r: (r["class"] == "A", r["class"], r["filename"]))
    with ThreadPoolExecutor(16) as ex:
        imgs = list(ex.map(render, [r["filename"] for r in rows]))
    with (DER / "read_queue.csv").open("w", encoding="utf-8", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["file", "class", "group", "images"])
        for i, (r, im) in enumerate(zip(rows, imgs)):
            w.writerow([r["filename"], r["class"], i // a.per, ";".join(im)])
    n = len(rows)
    print(f"{n} 件、{(n + a.per - 1) // a.per} 組（B・C {sum(r['class'] != 'A' for r in rows)} 件が先）")


if __name__ == "__main__":
    main()
