"""柱状図の孔口標高と、国土地理院の標高データ（DEM）の値を比べる。

使い方: python3 scripts/check_elev.py   （先に scripts/check_datum.py）
入力:   data/derived/datum_check.json（点の一覧と緯度経度）
        福岡市の boreholes.json（elevation_m、elevation_is_local_benchmark）、KuniJiban の XML（<孔口標高>）
出力:   data/derived/elev_check.json、data/derived/dem_cache.json（API の結果。座標 6 桁で丸めて保存）

DEM の値: 国土地理院の標高 API（getelevation.php）。1 m・5 m・10 m のうち、その地点にある細かい格子の値を返す。
差 = 柱状図の孔口標高 − DEM（m）。KuniJiban の点は、書かれたままの位置と、
日本測地系とみなして直した位置の両方で差を出し、直した位置のほうが差の小さい点を数える（コード 0 以外は対照）。
柱状図の標高が仮の基準（仮 B.M.）で書かれた点（福岡市の elevation_is_local_benchmark）は、差を出すが集計からは外す。
"""
import glob
import json
import re
import statistics as S
import time
import urllib.request
from collections import Counter
from pathlib import Path

from check_datum import tokyo_to_jgd

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "derived" / "dem_cache.json"
OUT = ROOT / "data" / "derived" / "elev_check.json"
URL = "https://cyberjapandata2.gsi.go.jp/general/dem/scripts/getelevation.php?lon={:.6f}&lat={:.6f}&outtype=JSON"
UA = {"User-Agent": "boring-survey-downloader"}


class Dem:
    def __init__(self):
        self.c = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        self.n = 0

    def __call__(self, lat, lon):
        k = f"{lat:.6f},{lon:.6f}"
        if k not in self.c:
            v = None
            for i in range(3):
                try:
                    r = json.loads(urllib.request.urlopen(urllib.request.Request(URL.format(lon, lat), headers=UA), timeout=20).read())
                    v = r.get("elevation")
                    v = None if v in ("-----", "", None) else float(v)
                    break
                except Exception:
                    time.sleep(2 * (i + 1))
            self.c[k] = v
            self.n += 1
            time.sleep(0.15)
            if self.n % 100 == 0:
                self.save()
        return self.c[k]

    def save(self):
        CACHE.write_text(json.dumps(self.c, indent=0), encoding="utf-8")


def elevations():
    e = {}
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    for b in json.loads(rel.read_text(encoding="utf-8")):
        e[("city", b["id"])] = (b["elevation_m"], bool(b.get("elevation_is_local_benchmark")), b["lat"], b["lon"], b["latlon_source"])
    for f in glob.glob(str(ROOT / "data" / "kunijiban" / "xml" / "boring" / "*.xml")):
        t = open(f, "rb").read().decode("cp932", errors="replace")
        m = re.search(r"<孔口標高>\s*([-\d.]+)\s*</孔口標高>", t)
        e[("kuni", Path(f).stem)] = (float(m.group(1)) if m else None, False, None, None, "xml")
    return e


def main():
    dem = Dem()
    pts = {(p["src"], p["id"]): p for p in json.loads((ROOT / "data" / "derived" / "datum_check.json").read_text(encoding="utf-8"))["点"]}
    rows = []
    for (src, i), (h, local, lat, lon, how) in elevations().items():
        p = pts.get((src, i))
        if p:
            lat, lon = p["lat"], p["lon"]
        if lat is None or h is None:
            continue
        r = {"src": src, "id": i, "how": how, "local_bm": local, "h": h, "group": p["group"] if p else f"福岡市 位置={how}"}
        r["dem_raw"] = dem(lat, lon)
        r["d_raw"] = None if r["dem_raw"] is None else round(h - r["dem_raw"], 2)
        if src == "kuni":  # すべての KuniJiban の点で、直した位置の差も出す（コード 01・02・1 は比べるための対照）
            r["dem_conv"] = dem(*tokyo_to_jgd(lat, lon))
            r["d_conv"] = None if r["dem_conv"] is None else round(h - r["dem_conv"], 2)
        rows.append(r)
    dem.save()
    summ = {}
    for g in sorted({r["group"] for r in rows}):
        rs = [r for r in rows if r["group"] == g and not r["local_bm"] and r["d_raw"] is not None]
        if not rs:
            continue
        a = [abs(r["d_raw"]) for r in rs]
        s = {"点": len(rs), "差の中央値": round(S.median(r["d_raw"] for r in rs), 2), "差の絶対値の中央値": round(S.median(a), 2),
             "差の絶対値 2 m 以上": sum(x >= 2 for x in a), "差の絶対値 5 m 以上": sum(x >= 5 for x in a)}
        cv = [r for r in rs if r.get("d_conv") is not None]
        if cv:
            s["直した位置のほうが差が小さい"] = sum(abs(r["d_conv"]) < abs(r["d_raw"]) for r in cv)
            s["直した位置の差の絶対値の中央値"] = round(S.median(abs(r["d_conv"]) for r in cv), 2)
        summ[g] = s
        print(g, s)
    OUT.write_text(json.dumps({"定義": __doc__.strip(), "集計": summ, "点": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("標高 API を新たに引いた回数", dem.n)


if __name__ == "__main__":
    main()
