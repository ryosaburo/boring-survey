"""B 系統（文字層が化けている PDF）の文字層を、元の文字に戻す。

使い方: python3 scripts/decode_b.py
入力:   data/raw/*.pdf, data/derived/city_classify.csv
出力:
  data/derived/ms_gid2uni.json     MS ゴシック・MS 明朝の字形の番号 → 文字（全 PDF の ToUnicode から集めた表）
  data/derived/b_text/<先頭8字>.txt  B 系統の文字層を戻したもの
必要:   pdfminer.six（pip3 install --user pdfminer.six）

化けている理由（2026-12-13 に 19b54866 で確認）:
  B の PDF は MS ゴシック・MS 明朝を CID フォント（Identity-H）で埋め込み、文字への対応表（ToUnicode）を付けていない。
  文字コードは MS フォントの字形の番号そのものなので、ToUnicode が付いた別の PDF（主に A 系統）の
  同じフォントから「字形の番号 → 文字」の表を作れば戻せる。
  フォントの種類（MSGothic / MSMincho / MSPGothic / MSPMincho）ごとに表を分け、フォントごとに引く。
  同じ番号に複数の文字が付いていた場合は、出た回数の多い方を使う（件数は標準出力に出す）。
"""
import collections
import csv
import io
import json
import re
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
from pdfminer.cmapdb import CMapParser, FileUnicodeMap  # noqa: E402
from pdfminer.high_level import extract_text  # noqa: E402
from pdfminer.pdfdocument import PDFDocument  # noqa: E402
from pdfminer.pdffont import PDFCIDFont  # noqa: E402
from pdfminer.pdfparser import PDFParser  # noqa: E402
from pdfminer.pdftypes import resolve1  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DER = ROOT / "data" / "derived"
TABLE = DER / "ms_gid2uni.json"
OUTDIR = DER / "b_text"


def family(name):
    n = re.sub(r"^[A-Z]{6}\+", "", name).replace("-", "").replace(",", "")
    m = re.match(r"(MSP?Gothic|MSP?Mincho)", n)
    return m.group(1) if m else None


def build_table():
    tab = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for p in sorted(RAW.glob("*.pdf")):
        try:
            doc = PDFDocument(PDFParser(p.open("rb")))
        except Exception:
            continue
        for xref in doc.xrefs:
            for oid in xref.get_objids():
                try:
                    o = doc.getobj(oid)
                except Exception:
                    continue
                if not isinstance(o, dict) or getattr(o.get("Subtype"), "name", None) != "Type0" or "ToUnicode" not in o:
                    continue
                try:
                    f = family(o["BaseFont"].name)
                    if not f:
                        continue
                    df = resolve1(resolve1(o["DescendantFonts"])[0])
                    c2g = df.get("CIDToGIDMap")
                    if c2g is not None and getattr(resolve1(c2g), "name", "") != "Identity":
                        continue
                    um = FileUnicodeMap()
                    CMapParser(um, io.BytesIO(resolve1(o["ToUnicode"]).get_data())).run()
                except Exception:
                    continue
                for cid, u in um.cid2unichr.items():
                    tab[f][cid][u] += 1
    table = {f: {str(cid): c.most_common(1)[0][0] for cid, c in d.items()} for f, d in tab.items()}
    for f, d in tab.items():
        print(f"{f}: {len(d)} 字形、複数の文字が付いた字形 {sum(len(c) > 1 for c in d.values())}")
    TABLE.write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")
    return table


def install(table):
    orig = PDFCIDFont.to_unichr

    def to_unichr(self, cid):
        if self.unicode_map is None:
            f = family(getattr(self, "basefont", "") or "")
            if f and str(cid) in table.get(f, {}):
                return table[f][str(cid)]
        return orig(self, cid)

    PDFCIDFont.to_unichr = to_unichr


def main():
    table = build_table()
    install(table)
    OUTDIR.mkdir(exist_ok=True)
    n = 0
    for r in csv.DictReader((DER / "city_classify.csv").open(encoding="utf-8")):
        if r["class"] != "B":
            continue
        t = extract_text(str(RAW / r["filename"]))
        (OUTDIR / f'{r["filename"][:8]}.txt').write_text(t, encoding="utf-8")
        n += 1
    print(f"B 系統 {n} 件を {OUTDIR.relative_to(ROOT)} に書いた")


if __name__ == "__main__":
    main()
