"""読み取った柱状図を、人に渡せる形（JSON・CSV・README）にまとめて zip にする。

使い方: python3 scripts/export_release.py   （先に check_extract.py と check_consistency.py）
入力:
  data/derived/claude_extract/*.json     1 件 1 ファイルの読み取り結果
  data/derived/city_points.csv           元の PDF の URL・系統・年度・位置（文字層／住所検索）
  db/coords_manual.csv                   手入力の座標（ほかのどの座標よりも優先する）
  data/derived/read_queue_sonnet.csv     Sonnet 5.5 で読んだもの。ただし data/derived/claude_extract_opus2/ に
                                         Opus 5.5 の読み直しがあるものは Opus 5.5（claude_extract に読み直しを入れてある）
  data/derived/extract_check.csv         文字層との突き合わせ（A・B）
  data/derived/consistency_check.csv     辻褄の検査
出力: data/artifacts/福岡市地質データ_<日付>/ と同名の .zip
  boreholes.json  1 地点 = 1 要素（層・標準貫入試験を入れ子で持つ）
  boreholes.csv / layers.csv / spt.csv   表に分けたもの（id でつながる）
  README.md       欄の意味・確かめ方・数・出典・免責

       data/derived/coords_todo.csv  位置が無い孔と、住所検索の点の孔（手入力の候補）

check（確かめた度合い）の決め方:
  text_match        A・B で、読んだ数値（層の下端・試験の深度・打撃回数・標高など）がすべて PDF の文字層に見つかった
  text_partial      A・B で、見つからない数値が 1 つ以上ある
  consistency_only  C（文字層なし）と、B のうち文字層を戻せなかったもの。辻褄の検査だけ
low_confidence: 読み手が confidence を high 以外にしたか、unreadable に何か書いたもの
"""
import csv
import datetime
import json
import shutil
from collections import defaultdict
from pathlib import Path

from coord_check import combine, load_manual, text_dms_ok

ROOT = Path(__file__).resolve().parent.parent
DER = ROOT / "data" / "derived"
EX = DER / "claude_extract"

LAT = (33.3, 34.0)
LON = (130.0, 130.7)


def ok_latlon(lat, lon):
    return lat is not None and lon is not None and LAT[0] < lat < LAT[1] and LON[0] < lon < LON[1]


def load_checks():
    rows = list(csv.DictReader((DER / "extract_check.csv").open(encoding="utf-8")))
    dep = defaultdict(lambda: [0, 0])
    tot = defaultdict(lambda: [0, 0])
    for r in rows:
        n, m = int(r["n"]), int(r["match"])
        tot[r["file"]][0] += n
        tot[r["file"]][1] += m
        if r["item"] in ("layer_bottom_m", "spt_depth_m"):
            dep[r["file"]][0] += n
            dep[r["file"]][1] += m
    skip = {f for f, (n, m) in dep.items() if n and m / n < 0.5}  # check_extract.py と同じ決め方
    text = {f: (n, m) for f, (n, m) in tot.items() if f not in skip}
    cons = defaultdict(lambda: [0, 0, []])
    for r in csv.DictReader((DER / "consistency_check.csv").open(encoding="utf-8")):
        c = cons[r["file"]]
        c[0] += int(r["n"])
        c[1] += int(r["ok"])
        if r["bad"]:
            c[2].append(f'{r["check"]}: {r["bad"]}')
    return text, cons


def main():
    pts = {r["filename"][:8]: r for r in csv.DictReader((DER / "city_points.csv").open(encoding="utf-8"))}
    sonnet = {r["file"][:8] for r in csv.DictReader((DER / "read_queue_sonnet.csv").open(encoding="utf-8"))} \
        if (DER / "read_queue_sonnet.csv").exists() else set()
    sonnet -= {p.stem for p in (DER / "claude_extract_opus2").glob("*.json")}
    text, cons = load_checks()
    manual = load_manual(ROOT / "db" / "coords_manual.csv")
    unknown = set(manual) - {f.stem for f in EX.glob("*.json")}
    if unknown:
        raise ValueError(f"coords_manual.csv の ID が読み取り結果に無い: {sorted(unknown)[:5]}")

    out = []
    for f in sorted(EX.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        p = pts[f.stem]
        # 柱状図に書かれた分・秒が 60 以上なら、柱状図の座標は使わない
        dms_ok = combine(text_dms_ok(d.get("lat_text")), text_dms_ok(d.get("lon_text")))
        if f.stem in manual:
            lat, lon, src = *manual[f.stem], "manual"
        elif dms_ok is not False and ok_latlon(d.get("lat"), d.get("lon")):
            lat, lon, src = d["lat"], d["lon"], "sheet"
        elif p["lat"]:
            lat, lon, src = float(p["lat"]), float(p["lon"]), p["loc_source"]
        else:
            lat, lon, src = None, None, None
        if f.stem in text:
            n, m = text[f.stem]
            check = "text_match" if n == m else "text_partial"
        else:
            n = m = None
            check = "consistency_only"
        cn, co, bad = cons.get(f.stem, [0, 0, []])
        conf = d.get("confidence") or {}
        low = any(v != "high" for v in conf.values()) or bool(d.get("unreadable"))
        et = d.get("elevation_text") or ""
        out.append({
            "id": f.stem,
            "source_pdf": p["filename"],
            "source_url": p["url"],
            "source_title": p["name"],
            "fiscal_year": p["year"],
            "pdf_class": p["class"],
            "survey_name": d.get("survey_name"),
            "boring_name": d.get("boring_name"),
            "location_text": d.get("location_text"),
            "lat": lat, "lon": lon, "latlon_source": src,
            "lat_text": d.get("lat_text"), "lon_text": d.get("lon_text"),
            "survey_period": d.get("survey_period"),
            "client": d.get("client"), "contractor": d.get("contractor"),
            "elevation_m": d.get("elevation_m"), "elevation_text": d.get("elevation_text"),
            "elevation_is_local_benchmark": any(k in et.upper() for k in ("KBM", "仮", "BM")) and "TP" not in et.upper(),
            "total_depth_m": d.get("total_depth_m"),
            # 本体で土の種類が書いてある一番深い所（層の下端の最大）。表題欄の総掘進長と違う柱状図がある
            "layers_bottom_m": max((L["bottom_m"] for L in d.get("layers") or [] if L.get("bottom_m") is not None), default=None),
            "groundwater_m": d.get("groundwater_m"), "groundwater_text": d.get("groundwater_text"),
            "layers": d.get("layers") or [],
            "spt": d.get("spt") or [],
            "read_by": "claude-sonnet-5-5" if f.stem in sonnet else "claude-opus-5-5",
            "check": check,
            "text_values_found": m, "text_values_total": n,
            "consistency_ok": co, "consistency_total": cn, "consistency_issues": bad,
            "low_confidence": low,
            "confidence": conf,
            "unreadable": d.get("unreadable") or [],
            "notes": d.get("notes"),
        })

    todo = sorted((b for b in out if b["latlon_source"] in (None, "address_gsi")), key=lambda b: (b["lat"] is not None, b["id"]))
    with (DER / "coords_todo.csv").open("w", encoding="utf-8-sig", newline="") as fo:
        w = csv.DictWriter(fo, ["id", "latlon_source", "lat", "lon", "location_text", "source_title", "source_url"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(todo)

    day = datetime.date.today().strftime("%Y%m%d")
    rel = ROOT / "data" / "artifacts" / f"福岡市地質データ_{day}"
    if rel.exists():
        shutil.rmtree(rel)
    rel.mkdir(parents=True)
    (rel / "boreholes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    flat = ["id", "source_title", "fiscal_year", "pdf_class", "survey_name", "boring_name", "location_text",
            "lat", "lon", "latlon_source", "survey_period", "client", "contractor", "elevation_m", "elevation_text",
            "elevation_is_local_benchmark", "total_depth_m", "layers_bottom_m", "groundwater_m", "groundwater_text",
            "read_by", "check", "low_confidence", "source_url"]
    with (rel / "boreholes.csv").open("w", encoding="utf-8-sig", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=flat + ["n_layers", "n_spt"])
        w.writeheader()
        for b in out:
            w.writerow({**{k: b[k] for k in flat}, "n_layers": len(b["layers"]), "n_spt": len(b["spt"])})
    with (rel / "layers.csv").open("w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["id", "top_m", "bottom_m", "soil", "color", "note"])
        for b in out:
            for L in b["layers"]:
                w.writerow([b["id"], L.get("top_m"), L.get("bottom_m"), L.get("soil"), L.get("color"), L.get("note")])
    with (rel / "spt.csv").open("w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["id", "depth_m", "blows_10cm_1", "blows_10cm_2", "blows_10cm_3", "n_value", "penetration_cm", "note"])
        for b in out:
            for s in b["spt"]:
                bl = (s.get("blows_10cm") or []) + [None] * 3
                w.writerow([b["id"], s.get("depth_m"), bl[0], bl[1], bl[2], s.get("n_value"), s.get("penetration_cm"), s.get("note")])

    # README の数はここで数える
    def cnt(pred):
        return sum(1 for b in out if pred(b))
    stats = {
        "n": len(out),
        "cls": {c: cnt(lambda b, c=c: b["pdf_class"] == c) for c in "ABC"},
        "check": {k: cnt(lambda b, k=k: b["check"] == k) for k in ("text_match", "text_partial", "consistency_only")},
        "low": cnt(lambda b: b["low_confidence"]),
        "depth_diff": cnt(lambda b: b["total_depth_m"] is not None and b["layers_bottom_m"] is not None
                          and abs(b["total_depth_m"] - b["layers_bottom_m"]) > 0.005),
        "loc": {(k or "none"): cnt(lambda b, k=k: b["latlon_source"] == k) for k in ("manual", "sheet", "pdf_text", "address_gsi", None)},
        "model": {k: cnt(lambda b, k=k: b["read_by"] == k) for k in ("claude-opus-5-5", "claude-sonnet-5-5")},
        "layers": sum(len(b["layers"]) for b in out),
        "spt": sum(len(b["spt"]) for b in out),
        "tv": (sum(b["text_values_found"] or 0 for b in out), sum(b["text_values_total"] or 0 for b in out)),
        "cv": (sum(b["consistency_ok"] for b in out), sum(b["consistency_total"] for b in out)),
    }
    tmpl = (ROOT / "scripts" / "release_readme.md").read_text(encoding="utf-8")
    (rel / "README.md").write_text(tmpl.format(day=datetime.date.today().isoformat(), s=stats), encoding="utf-8")
    z = shutil.make_archive(str(rel), "zip", rel.parent, rel.name)
    print(json.dumps(stats, ensure_ascii=False))
    print(z)


if __name__ == "__main__":
    main()
