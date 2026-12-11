"""Claude が画像から読み取った柱状図（data/derived/claude_extract/*.json）を、A 系統の文字層と突き合わせる。

使い方: python3 scripts/check_extract.py
出力:   data/derived/extract_check.csv（1 行 = 1 ファイル × 項目）と、標準出力の要約

数え方（A 系統だけ。B・C は文字層が使えないので数えない）:
  項目ごとに、読み取った数値を文字列にし（深度は小数 2 桁、打撃回数・N値は整数）、
  文字層（空白を除いた全文）にその文字列が現れるかを見る。
  現れれば「一致」。現れなければ「不一致」（読み違い、または文字層側の表記が違う）。
  これは「文字層にない数を作っていないか」を見る下限の検査で、位置（どの行の値か）までは確かめない。
"""
import csv
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "data" / "derived" / "claude_extract"
CLS = ROOT / "data" / "derived" / "city_classify.csv"
OUT = ROOT / "data" / "derived" / "extract_check.csv"


def flat_text(pdf):
    t = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")
    t = t.translate(str.maketrans("０１２３４５６７８９．", "0123456789."))
    return re.sub(r"\s", "", t)


def items(d):
    out = {"layer_bottom_m": [], "spt_depth_m": [], "spt_blows": [], "header": []}
    for L in d.get("layers") or []:
        if L.get("bottom_m") is not None:
            out["layer_bottom_m"].append(f'{float(L["bottom_m"]):.2f}')
    for s in d.get("spt") or []:
        if s.get("depth_m") is not None:
            out["spt_depth_m"].append(f'{float(s["depth_m"]):.2f}')
        for b in s.get("blows_10cm") or []:
            if b is not None:
                out["spt_blows"].append(str(int(b)))
    for k in ("elevation_m", "total_depth_m", "groundwater_m"):
        v = d.get(k)
        if v is not None:
            out["header"].append(f"{float(v):.2f}")
    return out


def main():
    cls = {r["filename"][:8]: r for r in csv.DictReader(CLS.open(encoding="utf-8"))}
    rows = []
    for f in sorted(EX.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        c = cls[f.stem]
        if c["class"] != "A":
            continue
        text = flat_text(ROOT / "data" / "raw" / c["filename"])
        for key, vals in items(d).items():
            hit = [v for v in vals if v in text or v.rstrip("0").rstrip(".") in text]
            miss = [v for v in vals if v not in hit]
            rows.append({"file": f.stem, "item": key, "n": len(vals), "match": len(hit), "miss_values": " ".join(miss)})
    with OUT.open("w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=["file", "item", "n", "match", "miss_values"])
        w.writeheader()
        w.writerows(rows)
    tot = {}
    for r in rows:
        t = tot.setdefault(r["item"], [0, 0])
        t[0] += r["n"]
        t[1] += r["match"]
    for k, (n, m) in tot.items():
        print(f"{k}: {m}/{n} が文字層に存在")
    for r in rows:
        if r["miss_values"]:
            print(" 不一致", r["file"], r["item"], r["miss_values"])


if __name__ == "__main__":
    main()
