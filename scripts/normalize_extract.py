"""読み取り結果の型のずれを直す（読み手の書き方の違いをそろえる）。

使い方: python3 scripts/normalize_extract.py
直すもの:
  spt[].blows_10cm に文字列（"21/5" など、10 cm に満たない区間の表記）が入っているとき、
  blows_10cm を null にして、表記を note の先頭に「打撃回数の表記: 17, 12, 21/5」として残す
  （read_prompt.md の決まり: 10 cm ごとでない記録は blows_10cm を空にし note に書く）。
  spt の並びが深度の順でないとき、深度の順に並べ替える（試験の値は変えない）。
直したファイルと行の数を標準出力に出す。何度かけても同じ結果になる。
"""
import json
from pathlib import Path

EX = Path(__file__).resolve().parent.parent / "data" / "derived" / "claude_extract"


def main():
    nf = nr = 0
    for f in sorted(EX.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        hit = 0
        for s in d.get("spt") or []:
            b = s.get("blows_10cm")
            if isinstance(b, list) and any(isinstance(x, str) for x in b):
                written = ", ".join("" if x is None else str(x) for x in b)
                s["note"] = f"打撃回数の表記: {written}" + (f"。{s['note']}" if s.get("note") else "")
                s["blows_10cm"] = None
                hit += 1
        spt = d.get("spt") or []
        if all(s.get("depth_m") is not None for s in spt) and spt != sorted(spt, key=lambda s: s["depth_m"]):
            d["spt"] = sorted(spt, key=lambda s: s["depth_m"])
            hit += 1
        if hit:
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            nf += 1
            nr += hit
            print(f.stem, hit)
    print(f"{nf} ファイル、{nr} 行を直した")


if __name__ == "__main__":
    main()
