"""実験 0：福岡市の柱状図と KuniJiban を、1 地点 1 行の学習用の表にする。

使い方: python3 scripts/build_dataset.py   （先に scripts/check_datum.py と scripts/check_elev.py）
出力:
  data/derived/sites.csv          1 地点 1 行（下の列）
  data/derived/kuni_spt.csv       KuniJiban の標準貫入試験（1 試験 1 行）
  data/derived/kuni_layers.csv    KuniJiban の土質の層（1 層 1 行）
  data/derived/dataset_summary.json  数と、外した地点・その理由

位置（すべて世界測地系の緯度経度にそろえる）:
  福岡市  柱状図・PDF の文字に書かれた緯度経度はそのまま使う（調査はすべて 2003 年以降で、
          逆ジオコーダの町名も書かれたままの位置のほうが合う。check_datum.py）。住所検索の点は pos_quality=address。
  KuniJiban  <測地系> が 0（DTD 2.x の日本測地系）の点だけ、国土地理院の近似式で世界測地系へ直す
          （直した位置のほうが孔口標高と DEM の差が小さい点が 34 点中 20 点。check_elev.py）。
支持層の深さ（n50_depth_m）: N 値（KuniJiban は合計打撃回数、福岡市は読み取った N 値）が 50 以上になった
  最初の試験の開始深度。届かなかった地点は n50_reached=0 とし、n50_depth_m に「少なくともこの深さより深い」
  下限として、掘った深さと最後の試験の深度の大きいほうを入れる。
project: 同じ工事（調査）の孔をまとめる鍵。福岡市は survey_name、KuniJiban は <調査名> から、年度と契約の番号
  （その 8、第 2 次、委託 3 など）を外して作る（project_key）。福岡市と KuniJiban で同じ名前なら同じ鍵になる。
  交差検証で同じ工事の孔を学習と答え合わせに分けないために使う。
in_city: 福岡市内の地点なら 1。福岡市の柱状図はすべて 1、KuniJiban は data/kunijiban/borings.csv（市区町村コード
  40131〜40137）にある地点だけ 1。周りの市町の地点（borings_around.csv、2026-12-13 追加）は 0 で、学習には使うが
  答え合わせには使わない（experiments/lib/common.py）。
同じ調査をまとめる: 2 点の距離が 20 m 未満で、掘った深さの差が 0.5 m 以下なら同じ調査とみなし、
  福岡市 → KuniJiban の順で先に出たほうを残す。
use=0 にする条件（学習に使わない）: 位置が無い／標準貫入試験が無い／DEM の値が無い（海の上の見込み）／
  同じ調査の重なり。
標高の +100 m 基準: 孔口標高 − DEM が 95〜105 m の点は、標高を 100 m 足した基準（地下鉄の調査など）で
  書いたとみなし、100 を引いて elev_plus100=1 を付ける。
孔口標高と DEM の差が 5 m 以上の点は use=1 のまま flag_elev=1 を付け、ユーザーが確かめる。
"""
import csv
import glob
import json
import math
import re
from collections import Counter
from pathlib import Path

from check_datum import tokyo_to_jgd

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "derived"
KX = 111.32 * math.cos(math.radians(33.6))  # km / 度（経度）
KY = 110.95


def g(t, k):
    m = re.search(r"<%s>\s*([^<]*?)\s*</%s>" % (k, k), t)
    return m.group(1) if m else None


NUM = r"[0-9０-９一二三四五六七八九十①-⑳]+"


def project_key(name):
    """工事名から、年度・契約の番号を外した鍵を作る（同じ工事の別契約を 1 つにまとめるため）。
    例: 「福岡４９７号今宿道路地質調査（その８）業務」と「（その１１）」は同じ鍵になる。"""
    t = re.sub(r"\s", "", name or "").translate(str.maketrans("０１２３４５６７８９（）", "0123456789()"))
    t = re.sub(r"^(H|R|S)?\d+_?", "", t)                         # 先頭の「H24」など
    t = re.sub(r"\([^()]*\)$", "", t)                              # 末尾の括弧書き（事業名の注記など）
    t = re.sub(r"(平成|令和|昭和)(\d+|元)年度", "", t)              # 「令和2年度」
    t = re.sub(r"\(?(その|第)%s(次|工区)?\)?" % NUM, "", t)       # 「（その8）」「第2次」
    t = re.sub(r"(委託|業務)%s$" % NUM, r"\1", t)                  # 「地質調査委託３」
    t = re.sub(r"%s$" % NUM, "", t)
    return t


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def n50(spt, depth):
    """spt: [(深度, N)]。返り値 (n50_depth, reached, max_spt_depth)"""
    s = sorted((d, n) for d, n in spt if d is not None and n is not None)
    if not s:
        return None, None, None
    hit = [d for d, n in s if n >= 50]
    last = s[-1][0]
    if hit:
        return hit[0], 1, last
    return max(last, depth or 0), 0, last


def city_rows(elev):
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    for b in json.loads(rel.read_text(encoding="utf-8")):
        depth, reached, last = n50([(s["depth_m"], s["n_value"]) for s in b["spt"]], b["total_depth_m"])
        e = elev.get(("city", b["id"]), {})
        yield {"site": "city_" + b["id"], "src": "city", "lat": b["lat"], "lon": b["lon"],
               "in_city": 1,
               "pos_quality": {"sheet": "written", "pdf_text": "written", "address_gsi": "address", "manual": "manual"}.get(b["latlon_source"], ""),
               "survey_year": "", "elev_m": b["elevation_m"], "elev_local_bm": int(bool(b.get("elevation_is_local_benchmark"))),
               "dem_m": e.get("dem_raw"), "total_depth_m": b["total_depth_m"], "n_spt": len(b["spt"]),
               "n50_depth_m": depth, "n50_reached": reached, "last_spt_m": last, "n_layers": len(b["layers"]),
               "name": b.get("source_title") or "",
               "project": project_key(b.get("survey_name") or b.get("source_title") or b["id"])}


def kuni_rows(elev, spt_out, lay_out):
    city_ids = {r["id"] for r in csv.DictReader((ROOT / "data" / "kunijiban" / "borings.csv").open(encoding="utf-8"))}
    for f in sorted(glob.glob(str(ROOT / "data" / "kunijiban" / "xml" / "boring" / "*.xml"))):
        t = open(f, "rb").read().decode("cp932", errors="replace")
        i = Path(f).stem
        lat = float(g(t, "緯度_度")) + float(g(t, "緯度_分")) / 60 + float(g(t, "緯度_秒")) / 3600
        lon = float(g(t, "経度_度")) + float(g(t, "経度_分")) / 60 + float(g(t, "経度_秒")) / 3600
        code = g(t, "測地系")
        e = elev.get(("kuni", i), {})
        dem = e.get("dem_raw")
        if code == "0":
            lat, lon = tokyo_to_jgd(lat, lon)
            dem = e.get("dem_conv")
        spt = []
        for blk in re.findall(r"<標準貫入試験>(.*?)</標準貫入試験>", t, re.S):
            d, n, p = fnum(g(blk, "標準貫入試験_開始深度")), fnum(g(blk, "標準貫入試験_合計打撃回数")), fnum(g(blk, "標準貫入試験_合計貫入量"))
            spt.append((d, n))
            spt_out.append({"site": "kuni_" + i, "depth_m": d, "blows": n, "penetration_cm": p})
        nl = 0
        for tag in ("土質岩種区分", "工学的地質区分名現場土質名"):
            for blk in re.findall(r"<%s>(.*?)</%s>" % (tag, tag), t, re.S):
                bot = fnum(g(blk, tag + "_下端深度"))
                name = g(blk, tag + "_土質岩種区分1") or g(blk, tag + "_" + tag) or ""
                if bot is not None:
                    lay_out.append({"site": "kuni_" + i, "bottom_m": bot, "soil": name})
                    nl += 1
        total = fnum(g(t, "総掘進長")) or fnum(g(t, "総削孔長"))
        depth, reached, last = n50(spt, total)
        yield {"site": "kuni_" + i, "src": "kuni", "lat": lat, "lon": lon,
               "in_city": int(i in city_ids),
               "pos_quality": "written_tokyo_converted" if code == "0" else "written",
               "survey_year": (g(t, "調査期間_開始年月日") or "")[:4], "elev_m": fnum(g(t, "孔口標高")), "elev_local_bm": 0,
               "dem_m": dem, "total_depth_m": total, "n_spt": len(spt),
               "n50_depth_m": depth, "n50_reached": reached, "last_spt_m": last, "n_layers": nl,
               "name": (g(t, "調査名") or "") + " " + (g(t, "ボーリング名") or ""),
               "project": project_key(g(t, "調査名") or i)}


def main():
    ev = json.loads((D / "elev_check.json").read_text(encoding="utf-8"))["点"]
    elev = {(r["src"], r["id"]): r for r in ev}
    spt_out, lay_out = [], []
    rows = list(city_rows(elev)) + list(kuni_rows(elev, spt_out, lay_out))
    why = Counter()
    kept = []
    # E33（2026-12-15）：標高のずれの地点を確かめた結果（data/derived/site_overrides.csv、experiments/E33_flag_check/apply.py）。
    # move は緯度経度と 5 m 標高を直す。local_bm は孔口標高を仮の基準とみなす。ground_changed は印だけ付ける（flag_elev=1 のまま）。
    ov = {o["site"]: o for o in csv.DictReader((D / "site_overrides.csv").open(encoding="utf-8"))} if (D / "site_overrides.csv").exists() else {}
    for r in rows:
        o = ov.get(r["site"], {})
        if o.get("kind") == "move" and r["pos_quality"] != "manual":  # 手入力の座標を優先する
            r["lat"], r["lon"], r["dem_m"] = float(o["lat"]), float(o["lon"]), float(o["dem_m"])
        if o.get("kind") == "local_bm":
            r["elev_local_bm"] = 1
        r["ground_changed"] = int(o.get("kind") == "ground_changed")
        # 孔口標高が仮の基準の地点は、特徴に使う標高（elev_m）を 5 m 標高にする。書かれた値は elev_written に残す
        r["elev_written"] = r["elev_m"]
        if r["elev_local_bm"] and r["dem_m"] is not None:
            r["elev_m"] = r["dem_m"]
    for r in rows:
        r["elev_plus100"] = 0
        if r["elev_m"] is not None and r["dem_m"] is not None and 95 <= r["elev_m"] - r["dem_m"] <= 105:
            r["elev_m"], r["elev_plus100"] = round(r["elev_m"] - 100, 3), 1
        r["flag_elev"] = int(r["elev_m"] is not None and r["dem_m"] is not None and not r["elev_local_bm"]
                             and abs(r["elev_m"] - r["dem_m"]) >= 5)
        reason = ""
        if r["lat"] is None:
            reason = "位置が無い"
        elif not r["n_spt"] or r["n50_depth_m"] is None:
            reason = "標準貫入試験が無い"
        elif r["dem_m"] is None:
            reason = "DEM の値が無い（海の上の見込み）"
        else:
            for k in kept:
                dist = math.hypot((r["lat"] - k["lat"]) * KY, (r["lon"] - k["lon"]) * KX) * 1000
                if dist < 20 and abs((r["total_depth_m"] or 0) - (k["total_depth_m"] or 0)) <= 0.5:
                    reason = "同じ調査の重なり（" + k["site"] + "）"
                    break
        r["use"], r["exclude_reason"] = (0, reason) if reason else (1, "")
        why[re.sub(r"（.*", "", reason) or "使う"] += 1
        if not reason:
            kept.append(r)
    cols = list(rows[0].keys())
    with (D / "sites.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(rows)
    for name, data in (("kuni_spt.csv", spt_out), ("kuni_layers.csv", lay_out)):
        with (D / name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, list(data[0].keys()))
            w.writeheader()
            w.writerows(data)
    use = [r for r in rows if r["use"]]
    summ = {
        "定義": __doc__.split("位置（")[1].strip(),
        "地点（福岡市＋KuniJiban）": len(rows),
        "学習に使う地点": len(use),
        "うち福岡市内": sum(r["in_city"] for r in use),
        "うち周りの市町（学習だけに使う）": sum(1 - r["in_city"] for r in use),
        "うち福岡市": sum(r["src"] == "city" for r in use),
        "うち KuniJiban": sum(r["src"] == "kuni" for r in use),
        "外した理由ごとの数": dict(why),
        "支持層に届いた地点": sum(r["n50_reached"] == 1 for r in use),
        "届かなかった地点": sum(r["n50_reached"] == 0 for r in use),
        "位置が住所検索の点（町丁目の代表点）": sum(r["pos_quality"] == "address" for r in use),
        "日本測地系から直した点": sum(r["pos_quality"] == "written_tokyo_converted" for r in use),
        "孔口標高と DEM の差が 5 m 以上（確かめる）": sum(r["flag_elev"] for r in use),
        "仮の基準で標高が書かれた点": sum(r["elev_local_bm"] for r in use),
        "+100 m 基準を直した点": sum(r["elev_plus100"] for r in use),
    }
    (D / "dataset_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in summ.items():
        if k != "定義":
            print(k, v)


if __name__ == "__main__":
    main()
