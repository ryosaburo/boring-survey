"""E33：標高のずれ（柱状図の孔口標高と 5 m 標高の差が 5 m 以上）で外した福岡市内の地点を、地図と文字起こしで確かめる。

使い方: uv run python experiments/E33_flag_check/check.py
入力:   data/derived/sites.csv（flag_elev=1・in_city=1・use=1 の地点）、
        福岡市の boreholes.json（文字起こし：調査名・位置の文字・緯度経度の文字・標高の文字）、
        KuniJiban の XML（<調査位置住所>・<孔口標高>・<調査名>）、
        5 m 標高のタイル（data/gsi/tiles/dem5a_png、experiments/features/terrain.py の elev）、
        国土地理院の逆ジオコーダ（scripts/check_datum.py の Rev。結果は data/derived/revgeo_cache.json に保存）
出力:   experiments/E33_flag_check/results/check.csv（地点ごと）、results/summary.json（集計と定義）

地点ごとに数えるもの:
  h          柱状図（文字起こし）の孔口標高。dem はその位置の 5 m 標高。diff = h − dem。
  addr_ok    柱状図の住所（福岡市は位置の文字、KuniJiban は <調査位置住所>、空なら調査名）に、
             その位置の町名（逆ジオコーダ、丁目を除く）が入っているか。1 / 0 / 空（住所に町名が書かれていない）。
  near_m     その位置から 1 km 以内で、5 m 標高が h と 1 m 以内で合う最も近い点までの距離（25 m 格子）。
  nb_n, nb_h_med, nb_dem_med
             別の工事の地点（福岡市内外・標高のずれの有無を問わない）で 300 m 以内のものの数、
             その孔口標高の中央値、その位置の 5 m 標高の中央値。
  proj_n, proj_diff_med
             同じ工事の地点の数と、その差（h − dem）の中央値。
判定（自動。人の確かめの代わりではなく、確かめる順を決めるため）:
  「位置が違う」     住所が合わない（addr_ok=0）。
  「標高が違う」     住所が合い、近くの別の工事の孔口標高の中央値が 5 m 標高と 2 m 以内で合い、h と 3 m 以上違う。
  「どちらも正しい」 住所が合い、近くの別の工事の孔口標高の中央値が h と 2 m 以内で合う（5 m 標高のほうが周りと違う）。
  「分からない」     上のどれでもない。
"""
import csv
import glob
import json
import re
import statistics as S
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "experiments" / "features"))
from check_datum import Rev, norm, town  # noqa: E402
from terrain import KX, KY, disk, elev  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


def xml_info():
    def g(t, k):
        m = re.search(r"<%s>\s*([^<]*?)\s*</%s>" % (k, k), t)
        return m.group(1) if m else ""
    out = {}
    for f in glob.glob(str(ROOT / "data" / "kunijiban*" / "xml" / "boring" / "*.xml")):
        t = open(f, "rb").read().decode("cp932", errors="replace")
        out[Path(f).stem] = {"addr": g(t, "調査位置住所"), "title": g(t, "調査名") + " " + g(t, "事業工事名"),
                             "h_text": g(t, "孔口標高"), "datum": g(t, "測地系")}
    return out


def main():
    rows = list(csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8")))
    target = [r for r in rows if r["flag_elev"] == "1" and r["in_city"] == "1" and r["use"] == "1"]
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    CB = {b["id"]: b for b in json.loads(rel.read_text(encoding="utf-8"))}
    XI = xml_info()
    rev = Rev()
    allxy = np.array([[float(r["lat"]), float(r["lon"])] for r in rows if r["lat"] and r["elev_m"]])
    allr = [r for r in rows if r["lat"] and r["elev_m"]]
    out = []
    for r in target:
        lat, lon, h = float(r["lat"]), float(r["lon"]), float(r["elev_m"])
        sid = r["site"].split("_", 1)[1]
        if r["src"] == "city":
            b = CB.get(sid, {})
            addr, title = b.get("location_text") or "", b.get("survey_name") or ""
            src_txt = {"h_text": b.get("elevation_text"), "latlon": f'{b.get("lat_text")} / {b.get("lon_text")}', "latlon_source": b.get("latlon_source")}
        else:
            x = XI.get(sid, {})
            addr, title = x.get("addr", ""), x.get("title", "")
            src_txt = {"h_text": x.get("h_text"), "latlon": "", "latlon_source": "XML 測地系 " + x.get("datum", "")}
        tw = town(rev(lat, lon))
        a = norm(addr) or norm(title)
        addr_ok = "" if not tw else ("1" if tw in a else ("0" if re.search(r"[区町丁目]", a) else ""))
        la, lo, dd = disk(lat, lon, 1.0)
        z = elev(la, lo)
        ok = np.abs(z - h) <= 1.0
        near = float(dd[ok].min() * 1000) if ok.any() else None
        dk = np.hypot((allxy[:, 0] - lat) * KY, (allxy[:, 1] - lon) * KX)
        nb = [allr[i] for i in np.where(dk <= 0.3)[0] if allr[i]["project"] != r["project"]]
        pj = [x for x in rows if x["project"] == r["project"] and x["elev_m"] and x["dem_m"]]
        rec = {"site": r["site"], "src": r["src"], "pos": r["pos_quality"], "name": r["name"], "addr": addr, "town_at_pos": tw,
               "addr_ok": addr_ok, "h": h, "dem": float(r["dem_m"]), "diff": round(h - float(r["dem_m"]), 2),
               "near_m": None if near is None else round(near), "nb_n": len(nb),
               "nb_h_med": round(S.median(float(x["elev_m"]) for x in nb), 2) if nb else None,
               "nb_dem_med": round(S.median(float(x["dem_m"]) for x in nb if x["dem_m"]), 2) if nb else None,
               "proj_n": len(pj), "proj_diff_med": round(S.median(float(x["elev_m"]) - float(x["dem_m"]) for x in pj), 2) if pj else None,
               "h_text": src_txt["h_text"], "latlon_text": src_txt["latlon"], "latlon_source": src_txt["latlon_source"],
               "lat": lat, "lon": lon}
        if addr_ok == "0":
            v = "位置が違う"
        elif addr_ok == "1" and rec["nb_h_med"] is not None and abs(rec["nb_h_med"] - h) <= 2:
            v = "どちらも正しい"
        elif addr_ok == "1" and rec["nb_h_med"] is not None and abs(rec["nb_h_med"] - rec["nb_dem_med"]) <= 2 and abs(rec["nb_h_med"] - h) >= 3:
            v = "標高が違う"
        else:
            v = "分からない"
        rec["auto"] = v
        out.append(rec)
    rev.save()
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "check.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    summ = {"定義": __doc__.strip(), "地点": len(out), "自動の判定": Counter(x["auto"] for x in out),
            "住所の照合": Counter(x["addr_ok"] or "町名なし" for x in out),
            "出どころ×位置の取り方": Counter(f'{x["src"]}・{x["pos"]}' for x in out)}
    (OUT / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
