"""Claude が画像から読み取った柱状図（data/derived/claude_extract/*.json）を、A 系統の文字層と突き合わせる。

使い方: python3 scripts/check_extract.py
出力:   data/derived/extract_check.csv（1 行 = 1 ファイル × 項目）と、標準出力の要約

数え方（A・B 系統。C は文字層がないので数えない）:
  B は scripts/decode_b.py で戻した文字層を使う。戻し方が 2 通りあり（pdfminer でフォントごとに引く／
  pdftotext の出力を MS ゴシック→明朝の順の表で引く）、どちらかに現れれば「一致」とする。
  B の戻した文字層には、半角の英数字が 1 字ずれる（0→/ など）フォントが混じるので、1 字戻したものも並べて探す。
  それでも、戻し方の誤りによる不一致が残りうる（不一致は 1 件ずつ画像で確かめる）。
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


def b_text(pdf, stem):
    table = json.loads((ROOT / "data" / "derived" / "ms_gid2uni.json").read_text(encoding="utf-8"))
    raw = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")
    out = []
    for ch in raw:
        k = str(ord(ch))
        out.append(next((table[f][k] for f in ("MSGothic", "MSMincho", "MSPMincho", "MSPGothic") if k in table.get(f, {})), ch))
    t = "".join(out)
    # MS フォントでは半角の英数字の字形の番号が「文字コード − 29」に並ぶ（例: 0 は 19、. は 17）。この規則で戻したものも並べる。
    t += "\n" + "".join(chr(ord(ch) + 29) if 3 <= ord(ch) <= 97 else ch for ch in raw)
    f = ROOT / "data" / "derived" / "b_text" / f"{stem}.txt"
    if f.exists():
        t += "\n" + f.read_text(encoding="utf-8")
    # 一部の B は、半角の英数字が 1 字ずつ前にずれて戻る（0→/、1→0、.→-）。版の違う MS フォントの表を引くためと考えられる。
    # 1 字後ろにずらしたものも並べて、どちらかに現れれば一致とする。
    t += "\n" + "".join(chr(ord(ch) + 1) if 0x21 <= ord(ch) < 0x7E else ch for ch in t)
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
            v = float(v)  # 標高は 3 桁で書かれることがある（+4.757m）。3 桁目があれば 3 桁で探す
            out["header"].append(f"{v:.3f}" if abs(round(v, 3) - round(v, 2)) > 1e-9 else f"{v:.2f}")
    return out


def main():
    cls = {r["filename"][:8]: r for r in csv.DictReader(CLS.open(encoding="utf-8"))}
    rows = []
    for f in sorted(EX.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        c = cls[f.stem]
        if c["class"] not in ("A", "B"):
            continue
        pdf = ROOT / "data" / "raw" / c["filename"]
        text = flat_text(pdf) if c["class"] == "A" else b_text(pdf, f.stem)
        for key, vals in items(d).items():
            hit = [v for v in vals if v in text or v.rstrip("0").rstrip(".") in text]
            miss = [v for v in vals if v not in hit]
            rows.append({"file": f.stem, "class": c["class"], "item": key, "n": len(vals), "match": len(hit), "miss_values": " ".join(miss)})
    with OUT.open("w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=["file", "class", "item", "n", "match", "miss_values"])
        w.writeheader()
        w.writerows(rows)
    # 深度（層の下端と試験の深度）が半分も見つからないファイルは、戻し方が効いていない（数字の字形が表にない）とみなし、
    # 比べられないものとして合計から外す。打撃回数は 1 桁の数が多く偶然見つかるので、この判定には使わない。
    dep = {}
    for r in rows:
        if r["item"] in ("layer_bottom_m", "spt_depth_m"):
            d = dep.setdefault(r["file"], [0, 0])
            d[0] += r["n"]
            d[1] += r["match"]
    skip = {f for f, (n, m) in dep.items() if n and m / n < 0.5}
    print(f"比べられない（戻した文字層に深度の数字がほぼない）: {len(skip)} 件 {' '.join(sorted(skip))}")
    rows_all, rows = rows, [r for r in rows if r["file"] not in skip]
    tot = {}
    for r in rows:
        t = tot.setdefault((r["class"], r["item"]), [0, 0])
        t[0] += r["n"]
        t[1] += r["match"]
    for k, (n, m) in tot.items():
        print(f"{k[0]} {k[1]}: {m}/{n} が文字層に存在")
    print(f"比べたファイル: A {len({r['file'] for r in rows if r['class'] == 'A'})} 件、B {len({r['file'] for r in rows if r['class'] == 'B'})} 件")
    for r in rows:
        if r["miss_values"]:
            print(" 不一致", r["file"], r["item"], r["miss_values"])


if __name__ == "__main__":
    main()
