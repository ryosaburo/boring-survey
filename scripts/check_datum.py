"""柱状図に書かれた緯度経度が、日本測地系（旧）か世界測地系（今）かを確かめる。

使い方: python3 scripts/check_datum.py
入力:   data/artifacts/福岡市地質データ_*/boreholes.json（福岡市。latlon_source が sheet・pdf_text の点）
        data/kunijiban/xml/boring/*.xml（KuniJiban。<測地系> の値と <調査位置住所>）
出力:   data/derived/datum_check.json（点ごとの結果と集計）
        data/derived/revgeo_cache.json（国土地理院の逆ジオコーダの結果。座標 6 桁で丸めて保存）

確かめ方:
  1 点ごとに「書かれたまま」と「日本測地系とみなして世界測地系へ直した位置」の 2 つを作り、
  国土地理院の逆ジオコーダで町名を引く。柱状図に書かれた住所に、その町名が入っていれば「合う」とする。
  町名は「〇丁目」を除いた部分で比べる（住所に丁目が書かれていないことがあるため）。
  日本測地系 → 世界測地系の換算は、国土地理院の公開している近似式（誤差は数 m）を使う:
    lat_w = lat - 0.00010695*lat + 0.000017464*lon + 0.0046017
    lon_w = lon - 0.000046038*lat - 0.000083043*lon + 0.010040
  集計は、2 つの位置で合う／合わないが分かれた点だけを数える（両方合う点は町の中ほどで、区別に使えない）。
KuniJiban の <測地系> のコード（DTD 2.x: 0 = 日本測地系、1 = 世界測地系。DTD 4.00: 01 = JGD2000、02 = JGD2011）。
"""
import glob
import json
import re
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "derived" / "revgeo_cache.json"
OUT = ROOT / "data" / "derived" / "datum_check.json"
URL = "https://mreversegeocoder.gsi.go.jp/reverse-geocoder/LonLatToAddress?lat={:.6f}&lon={:.6f}"
UA = {"User-Agent": "boring-survey-downloader"}
KAN = "〇一二三四五六七八九"


def tokyo_to_jgd(lat, lon):
    return (lat - 0.00010695 * lat + 0.000017464 * lon + 0.0046017,
            lon - 0.000046038 * lat - 0.000083043 * lon + 0.010040)


def town(lv01):
    """「赤坂二丁目」→「赤坂」。大字・字も外す。"""
    t = re.sub(r"[〇一二三四五六七八九十0-9０-９]+丁目$", "", lv01 or "")
    return re.sub(r"^(大字|字)", "", t)


def norm(addr):
    a = (addr or "").translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    return re.sub(r"\s", "", a)


class Rev:
    def __init__(self):
        self.c = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        self.n = 0

    def __call__(self, lat, lon):
        k = f"{lat:.6f},{lon:.6f}"
        if k not in self.c:
            req = urllib.request.Request(URL.format(lat, lon), headers=UA)
            for i in range(3):
                try:
                    r = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8") or "{}")
                    break
                except Exception:
                    time.sleep(2 * (i + 1))
            else:
                r = {}
            self.c[k] = (r.get("results") or {}).get("lv01Nm", "")
            self.n += 1
            time.sleep(0.15)
            if self.n % 100 == 0:
                self.save()
        return self.c[k]

    def save(self):
        CACHE.write_text(json.dumps(self.c, ensure_ascii=False, indent=0), encoding="utf-8")


def xml_points():
    def g(t, k):
        m = re.search(r"<%s>\s*([^<]*?)\s*</%s>" % (k, k), t)
        return m.group(1) if m else None
    for f in sorted(glob.glob(str(ROOT / "data" / "kunijiban" / "xml" / "boring" / "*.xml"))):
        t = open(f, "rb").read().decode("cp932", errors="replace")
        lat = float(g(t, "緯度_度")) + float(g(t, "緯度_分")) / 60 + float(g(t, "緯度_秒")) / 3600
        lon = float(g(t, "経度_度")) + float(g(t, "経度_分")) / 60 + float(g(t, "経度_秒")) / 3600
        addr = g(t, "調査位置住所") or ""
        how = "住所"
        if not addr:  # DTD 2.x は住所の欄が空のことが多い。調査名・事業名の地名で代える
            addr, how = (g(t, "調査名") or "") + (g(t, "事業工事名") or ""), "調査名"
        yield {"src": "kuni", "id": Path(f).stem, "lat": lat, "lon": lon,
               "group": f"KuniJiban 測地系コード {g(t, '測地系') or 'なし'}（{how}で照合）", "addr": addr,
               "year": int((g(t, "調査期間_開始年月日") or "0")[:4] or 0)}


def survey_year(t):
    """調査期間の文字から西暦の年を出す。元号が書かれていない 2 桁の年は、45 以上を昭和、45 未満を平成とみなす
    （福岡市の柱状図は昭和 40 年代から令和までのため）。"""
    t = (t or "").translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    m = re.search(r"(19\d\d|20\d\d)", t)
    if m:
        return int(m.group(1))
    m = re.search(r"(昭和|平成|令和|[SHR])\s*(\d{1,2})", t)
    if m:
        return {"昭和": 1925, "S": 1925, "平成": 1988, "H": 1988, "令和": 2018, "R": 2018}[m.group(1)] + int(m.group(2))
    m = re.match(r"\s*(\d{1,2})\s*年", t)
    if m:
        n = int(m.group(1))
        return 1925 + n if n >= 45 else 1988 + n
    return None


def city_points():
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    for b in json.loads(rel.read_text(encoding="utf-8")):
        if b["latlon_source"] in ("sheet", "pdf_text") and b["lat"] is not None:
            y = survey_year(b.get("survey_period"))
            era = "調査年不明" if y is None else "調査 2001 年以前" if y <= 2001 else "調査 2002 年" if y == 2002 else "調査 2003 年以降"
            yield {"src": "city", "id": b["id"], "lat": b["lat"], "lon": b["lon"],
                   "group": "福岡市 " + era, "addr": b.get("location_text"), "year": y}


def main():
    rev = Rev()
    rows = []
    for p in list(xml_points()) + list(city_points()):
        a = norm(p["addr"])
        wlat, wlon = tokyo_to_jgd(p["lat"], p["lon"])
        t_raw, t_cnv = town(rev(p["lat"], p["lon"])), town(rev(wlat, wlon))
        p.update(town_raw=t_raw, town_conv=t_cnv,
                 ok_raw=bool(t_raw) and t_raw in a, ok_conv=bool(t_cnv) and t_cnv in a)
        rows.append(p)
    rev.save()
    summ = defaultdict(Counter)
    for p in rows:
        s = summ[p["group"]]
        s["点"] += 1
        if not p["addr"]:
            s["住所なし"] += 1
        elif p["ok_raw"] and not p["ok_conv"]:
            s["書かれたままだけ合う"] += 1
        elif p["ok_conv"] and not p["ok_raw"]:
            s["直した位置だけ合う"] += 1
        elif p["ok_raw"]:
            s["両方合う"] += 1
        else:
            s["両方合わない"] += 1
    out = {"定義": __doc__.split("確かめ方:")[1].strip(), "集計": {k: dict(v) for k, v in sorted(summ.items())}, "点": rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in sorted(summ.items()):
        print(k, dict(v))
    print("逆ジオコーダを新たに引いた回数", rev.n)


if __name__ == "__main__":
    main()
