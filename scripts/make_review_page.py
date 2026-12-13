"""人が画像で確かめる所を 1 ページにまとめる（柱状図の画像に、確かめる数字の位置の印を付ける）。

使い方: python3 scripts/make_review_page.py
入力:
  data/derived/compare_reads.csv       2 回の読み取り（Sonnet の控えと Opus の読み直し）の食い違い（compare_reads.py が作る）
  data/derived/consistency_check.csv   辻褄の合わない所（check_consistency.py が作る）
  data/derived/extract_check.csv       PDF の文字層に見つからない値（check_extract.py が作る）。比べられないファイルは除く
  data/derived/page_img/<8>-<p>.png    300 dpi のページ画像
  data/artifacts/福岡市地質データ_*/boreholes.json   元の PDF の URL と、いまの値
出力: data/artifacts/review_<YYYYMMDD>/index.html と img/<8>-<p>.jpg（幅 1600 px）

印の位置: A 系統（文字層が正しい）だけ、pdftotext -bbox で数字の位置を取り、ページ上の割合で重ねる。
B・C は文字層が使えないので、辻褄の合わない所だけ scripts/review_marks_manual.json（画像を見て決めた位置）で印を付ける。
"""
import csv
import html
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DER = ROOT / "data" / "derived"
LABEL = {"header": "標高・深さ・水位", "layer_bottom": "層の境目", "spt_depth": "試験の深度",
         "spt_n": "N 値", "spt_blows": "10 cm ごとの打撃回数"}
CHECK = {"layer_contiguous": "層の上端と下端がつながらない", "layer_to_total": "最後の層の下端と掘った深さが違う",
         "spt_sum": "打撃回数の合計と N 値が違う", "spt_increasing": "試験の深度が浅くなる",
         "layer_first_zero": "最初の層が 0 m から始まらない"}
SHIFT_MIN = 6  # 試験の深度の食い違いがこの数以上のファイルは、深度の並びをまとめて見せる


def words(pdf):
    """ページごとの [(text, x0, y0, x1, y1) を 0〜1 の割合で]"""
    out = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")
    pages = []
    for m in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', out, re.S):
        W, H = float(m.group(1)), float(m.group(2))
        ws = [(html.unescape(t), float(a) / W, float(b) / H, float(c) / W, float(d) / H)
              for a, b, c, d, t in re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)<', m.group(3))]
        pages.append(ws)
    return pages


def find(pages, value):
    """value（"1.15" など）を含む語の位置。前後が数字の語は除く"""
    hits = []
    pat = re.compile(r"(?<![\d.])" + re.escape(value) + r"(?![\d])")
    for p, ws in enumerate(pages, 1):
        for t, x0, y0, x1, y1 in ws:
            if pat.search(t):
                hits.append([p, round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)])
    return hits


def main():
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    B = {b["id"]: b for b in json.loads(rel.read_text(encoding="utf-8"))}
    raw = {p.name[:8]: p for p in (ROOT / "data" / "raw").glob("*.pdf")}
    items = defaultdict(list)  # file -> [{kind, label, a, b, marks:[(value, color)]}]

    rows = list(csv.DictReader((DER / "compare_reads.csv").open(encoding="utf-8")))
    depth_rows = defaultdict(list)
    for r in rows:
        if r["item"] == "spt_depth":
            depth_rows[r["file"]].append(r)
    for f, rs in depth_rows.items():
        s_only = [r["key"] for r in rs if r["first"] == "True"]
        o_only = [r["key"] for r in rs if r["second"] == "True"]
        if len(rs) >= SHIFT_MIN:
            sh = [f"{float(o) - float(s):+.2f}" for s, o in zip(s_only, o_only)]
            common = max(set(sh), key=sh.count) if sh else ""
            items[f].append({"kind": "reads", "what": "試験の深度（まとめて）",
                             "a": f"Sonnet だけ {len(s_only)} 個: " + ", ".join(s_only[:6]) + (" …" if len(s_only) > 6 else ""),
                             "b": f"Opus だけ {len(o_only)} 個: " + ", ".join(o_only[:6]) + (" …" if len(o_only) > 6 else ""),
                             "hint": f"多くは Opus − Sonnet = {common} m のずれ。表の試験深度の欄で、Opus の値（試験の開始深度）が正しいかを見る",
                             "marks": [(v, "s") for v in s_only[:3]] + [(v, "o") for v in o_only[:3]]})
        else:
            for r in rs:
                who = "Sonnet だけにある" if r["first"] == "True" else "Opus だけにある"
                items[f].append({"kind": "reads", "what": f"試験の深度 {r['key']} m", "a": who, "b": "",
                                 "hint": "", "marks": [(r["key"], "s" if r["first"] == "True" else "o")]})
    for r in rows:
        if r["item"] == "spt_depth":
            continue
        f, k = r["file"], r["key"]
        if r["item"] == "layer_bottom":
            a = "あり" if r["first"] == "True" else "なし"
            b = "あり" if r["second"] == "True" else "なし"
            what, mk = f"層の境目 {k} m", [(k, "o")]
        elif r["item"] == "header":
            a, b = r["first"] or "空欄", r["second"] or "空欄"
            what, mk = {"elevation_m": "標高", "total_depth_m": "掘った深さ", "groundwater_m": "水位"}[k], \
                [(v, c) for v, c in ((r["first"], "s"), (r["second"], "o")) if v]
        else:
            a, b = r["first"], r["second"]
            what, mk = f"{LABEL[r['item']]}（深度 {k} m の試験）", [(k, "o")]
        items[f].append({"kind": "reads", "what": what, "a": f"Sonnet: {a}", "b": f"Opus: {b}", "hint": "", "marks": mk})

    # 辻褄の合わない所: 何が合わないかを言葉にし、系統ごとに読み違いの見込みを添える
    cls_hint = {"C": "スキャン画像で、照合できる文字がない。読み違いの見込みが一番高い",
                "B": "文字層が化けていて、照合が一部しかできていない",
                "A": "数字はどれも PDF の文字にあった。PDF 自体がそう書いている見込みが高い"}
    reader_note = {}  # 読み手が報告に書いたこと（scripts/read_prompt*.md の最後の報告から写した）
    for f, t in (("c05548ab", "読み手の報告：表題欄の掘った深さは 11.00 m、柱状図は 11.34 m まで"),
                 ("dc2416da", "読み手の報告：4.60〜7.70 m に境目の深度が印字されていない層が 4 つあり、深度を空欄にした"),
                 ("6f7c9dfe", "読み手の報告：40 cm で換算した N 値で、PDF のとおり"),
                 ("e646e626", "この試験は Sonnet の N 値が 5 で、読み取りも割れている"),
                 ("abb0e92f", "最初の区間の 0 は自沈かもしれない")):
        reader_note[f] = t
    for r in csv.DictReader((DER / "consistency_check.csv").open(encoding="utf-8")):
        if not r["bad"]:
            continue
        f, bad = r["file"], r["bad"]
        vals = re.findall(r"\d+\.\d+", bad)
        what, a = CHECK.get(r["check"], r["check"]), bad
        if r["check"] == "spt_sum":
            parts = []
            for d, bl, n in re.findall(r"([\d.]+):\[([^\]]*)\]=([\d.]+)", bad):
                xs = [int(x) for x in bl.split(",")]
                parts.append(f"{float(d):.2f} m の試験：打撃回数 {'・'.join(map(str, xs))}（計 {sum(xs)}）なのに N 値 {n}")
            a = "／".join(parts)
            look = "打撃回数か N 値のどちらかの読み違いか、PDF がそう書いているか"
        elif r["check"] == "layer_to_total":
            x, y = bad.split("/")
            a = f"最後の層の下端 {x} m、掘った深さ {y} m"
            look = "どちらかの読み違いか、PDF がそう書いているか"
        elif r["check"] == "layer_contiguous":
            x, y = bad.split("/")
            a = f"層の下端 {x} m の次の層が {y} m から始まる"
            look = "間の層が抜けていないか"
        elif r["check"] == "spt_increasing":
            x, y = bad.split("->")
            a = f"試験の深度が {x} m の次に {y} m と浅くなる"
            look = f"{y} は別の数字の読み違いか"
        else:
            look = ""
        hint = "見ること：" + look + "。" + cls_hint[B[f]["pdf_class"]] + (f"。{reader_note[f]}" if f in reader_note else "")
        items[f].append({"kind": "cons", "what": what, "a": a, "b": "", "hint": hint,
                         "marks": [(f"{float(v):.2f}", "o") for v in vals[:4]]})

    skip = set()
    for r in csv.DictReader((DER / "extract_check.csv").open(encoding="utf-8")):
        if r["match"] != r["n"] and (int(r["n"]) and int(r["match"]) / int(r["n"]) < 0.5 and r["item"] != "header"):
            skip.add(r["file"])
    for r in csv.DictReader((DER / "extract_check.csv").open(encoding="utf-8")):
        if r["match"] == r["n"] or r["file"] in skip:
            continue
        items[r["file"]].append({"kind": "text", "what": f"PDF の文字にない値（{LABEL.get(r['item'].replace('_m', ''), r['item'])}）",
                                 "a": r["miss_values"], "b": "", "hint": "", "marks": []})

    out = ROOT / "data" / "artifacts" / f"review_{date.today():%Y%m%d}"
    (out / "img").mkdir(parents=True, exist_ok=True)
    order = {"reads": 0, "cons": 1, "text": 2}
    manual = json.loads((ROOT / "scripts" / "review_marks_manual.json").read_text(encoding="utf-8"))
    manual.pop("_説明", None)
    cards = []
    for f in sorted(items, key=lambda f: (min(order[i["kind"]] for i in items[f]), -len(items[f]), f)):
        b = B[f]
        pages = words(raw[f]) if b["pdf_class"] == "A" else []
        marks = []
        for i, it in enumerate(items[f]):
            for v, c in it.pop("marks"):
                for h in find(pages, v)[:4]:
                    marks.append([c, v] + h + [i])  # [色, 値, ページ, x0, y0, x1, y1, 項目の番号]
        if f in manual:  # 文字層から位置が取れない B・C は、画像を見て決めた枠を辻褄の項目に付ける
            ci = next(i for i, it in enumerate(items[f]) if it["kind"] == "cons")
            marks += [["o", lab, p, x0, y0, x1, y1, ci] for lab, p, x0, y0, x1, y1 in manual[f]]
        n_pages = len(sorted(DER.glob(f"page_img/{f}-*.png")))
        used = sorted({m[2] for m in marks}) or [1]
        imgs = []
        for p in range(1, n_pages + 1):
            if p not in used and n_pages > 1:
                continue
            src = DER / "page_img" / f"{f}-{p}.png"
            dst = out / "img" / f"{f}-{p}.jpg"
            if not dst.exists():
                im = Image.open(src).convert("L")
                im.thumbnail((1600, 2400))
                im.save(dst, quality=72, optimize=True)
            imgs.append({"p": p, "src": f"img/{f}-{p}.jpg"})
        cards.append({"id": f, "cls": b["pdf_class"], "url": b["source_url"], "title": b.get("boring_name") or "",
                      "survey": b.get("survey_name") or "", "items": items[f], "imgs": imgs, "marks": marks})
    tpl = (ROOT / "scripts" / "review_page.html").read_text(encoding="utf-8")
    data = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    (out / "index.html").write_text(tpl.replace("/*DATA*/[]", data), encoding="utf-8")
    kinds = defaultdict(set)
    for c in cards:
        for i in c["items"]:
            kinds[i["kind"]].add(c["id"])
    print(out, len(cards), "件", {k: len(v) for k, v in kinds.items()},
          "画像", len(list((out / "img").glob("*.jpg"))), "枚")


if __name__ == "__main__":
    main()
