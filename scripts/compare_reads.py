"""同じ柱状図を 2 回読んだ結果（例: Sonnet と Opus）を、値ごとに突き合わせる。

使い方: python3 scripts/compare_reads.py [第1の読み取りのフォルダ] [第2の読み取りのフォルダ]
既定:   data/derived/claude_extract_sonnet（Sonnet で読んだ 91 件の控え）と data/derived/claude_extract_opus2（Opus で読み直したもの）
出力:   data/derived/compare_reads.csv（1 行 = 食い違った値）と、標準出力の要約

比べ方（2 つの両方にあるファイルだけ）:
  header   elevation_m, total_depth_m, groundwater_m を小数 2 桁で比べる
  layers   層の下端の深度の集合（小数 2 桁）。片方にしかない深度を食い違いとする
  spt      試験の深度（小数 2 桁）で行を合わせ、N 値と 10cm ごとの打撃回数を比べる。片方にしかない深度も食い違い
  一致率 = 一致した値の数 / 比べた値の数（項目ごと）
どちらが正しいかは決めない。食い違いは、PDF の文字層（A）や画像で確かめる。
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def f2(v):
    return None if v is None else f"{float(v):.2f}"


def main():
    a_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "derived" / "claude_extract_sonnet"
    b_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data" / "derived" / "claude_extract_opus2"
    tot = defaultdict(lambda: [0, 0])
    rows = []
    files = sorted(p.stem for p in b_dir.glob("*.json") if (a_dir / p.name).exists())
    for stem in files:
        A = json.loads((a_dir / f"{stem}.json").read_text(encoding="utf-8"))
        B = json.loads((b_dir / f"{stem}.json").read_text(encoding="utf-8"))

        def add(item, key, va, vb):
            tot[item][0] += 1
            if va == vb:
                tot[item][1] += 1
            else:
                rows.append({"file": stem, "item": item, "key": key, "first": va, "second": vb})

        for k in ("elevation_m", "total_depth_m", "groundwater_m"):
            add("header", k, f2(A.get(k)), f2(B.get(k)))
        la = {f2(L.get("bottom_m")) for L in A.get("layers") or [] if L.get("bottom_m") is not None}
        lb = {f2(L.get("bottom_m")) for L in B.get("layers") or [] if L.get("bottom_m") is not None}
        for d in sorted(la | lb, key=float):
            add("layer_bottom", d, d in la, d in lb)
        sa = {f2(s["depth_m"]): s for s in A.get("spt") or [] if s.get("depth_m") is not None}
        sb = {f2(s["depth_m"]): s for s in B.get("spt") or [] if s.get("depth_m") is not None}
        for d in sorted(set(sa) | set(sb), key=float):
            if d not in sa or d not in sb:
                add("spt_depth", d, d in sa, d in sb)
                continue
            add("spt_depth", d, True, True)
            add("spt_n", d, sa[d].get("n_value"), sb[d].get("n_value"))
            ba = [x for x in sa[d].get("blows_10cm") or [] if x is not None]
            bb = [x for x in sb[d].get("blows_10cm") or [] if x is not None]
            if ba and bb:
                add("spt_blows", d, ba, bb)
    out = ROOT / "data" / "derived" / "compare_reads.csv"
    with out.open("w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=["file", "item", "key", "first", "second"])
        w.writeheader()
        w.writerows(rows)
    print(f"比べたファイル: {len(files)} 件")
    for k, (n, ok) in tot.items():
        print(f"  {k}: {ok}/{n} 一致")
    by = defaultdict(int)
    for r in rows:
        by[r["file"]] += 1
    print("食い違いの多いファイル:", sorted(by.items(), key=lambda x: -x[1])[:10])


if __name__ == "__main__":
    main()
