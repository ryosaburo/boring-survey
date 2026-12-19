"""KuniJiban（国土地盤情報検索サイト）から福岡市内のボーリングを取得する。

福岡市オープンデータ（scripts/download.py → data/raw/）とは分けて、data/kunijiban/ に置く。

使い方: python3 scripts/download_kunijiban.py [--around]
  --around  福岡市の外（BBOX の中の周りの市町）の地点の XML も取る（実験で学習に足すため。2026-12-13 追加）
出力（data/kunijiban/）:
  search.ndjson     福岡市を囲む四角（BBOX）で検索した全件（周りの市町を含む）
  geocode.json      座標 → 市区町村コード（国土地理院 逆ジオコーダ）。途中再開用のキャッシュ
  borings.csv       福岡市内（市区町村コード 40131〜40137）の地点だけの一覧
  borings_around.csv  --around のとき、福岡市の外の地点の一覧（列は borings.csv と同じ。ward は市区町村コード）
  xml/boring/<id>.xml    ボーリング交換用データ（BED0400 など、Shift_JIS のまま保存）
  xml/soiltest/<id>.xml  土質試験結果一覧表（ST0400 など、あるものだけ）
  missing.txt       XML がある印なのに取れなかったもの
  SOURCE.txt        出典・利用規約・取得日
標準ライブラリのみ。取得済みのファイルは飛ばすので、止まっても再実行で続きから取れる。

利用規約: https://www.kunijiban.pwri.go.jp/jp/terms.html
  複製・改変・頒布・販売は許諾されている。第三者に渡すときは
  「国土地盤情報検索サイトにある地盤情報であること」を表示する。データに著作権を設定しない。
"""
import csv
import datetime
import sys
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "kunijiban"
UA = {"User-Agent": "boring-survey-downloader"}

KJ = "https://www.kunijiban.pwri.go.jp/viewer/"
GSI = "https://mreversegeocoder.gsi.go.jp/reverse-geocoder/LonLatToAddress"
# 福岡市全体（小呂島・玄界島・志賀島・早良区南端を含む）を囲む四角。北, 西, 南, 東
BBOX = (33.90, 130.10, 33.40, 130.55)
FUKUOKA_WARDS = {
    "40131": "東区", "40132": "博多区", "40133": "中央区", "40134": "南区",
    "40135": "西区", "40136": "城南区", "40137": "早良区",
}
KJ_INTERVAL = 1.0   # KuniJiban へは 1 秒に 1 回
GSI_INTERVAL = 0.5


def fetch(url, timeout=60):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except Exception:  # noqa: BLE001
            if attempt == 4:
                raise
            time.sleep(min(60, 2 ** (attempt + 1)))


def search_all():
    path = OUT / "search.ndjson"
    if path.exists():
        return [json.loads(line) for line in path.open(encoding="utf-8")]
    bbox = ",".join(str(v) for v in BBOX)
    rows, page, pages = [], 1, 1
    while page <= pages:
        q = urllib.parse.urlencode({"bbox": bbox, "page": page})
        body, _ = fetch(f"{KJ}server/search.php?{q}")
        data = json.loads(body)["data"]
        pages = data["meta"]["pages"]
        rows += data["values"]
        print(f"search {page}/{pages}", flush=True)
        page += 1
        time.sleep(KJ_INTERVAL)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return rows


def geocode(rows):
    path = OUT / "geocode.json"
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for i, r in enumerate(rows, 1):
        key = str(r["id"])
        if key in cache:
            continue
        try:
            lat, lon = float(r["latitude"]), float(r["longitude"])
            q = urllib.parse.urlencode({"lat": lat, "lon": lon})
            body, _ = fetch(f"{GSI}?{q}")
            res = json.loads(body).get("results") or {}
            cache[key] = {"muniCd": res.get("muniCd", ""), "lv01Nm": res.get("lv01Nm", "")}
        except (TypeError, ValueError):
            cache[key] = {"muniCd": "", "lv01Nm": ""}  # 座標がない・読めない
        if i % 50 == 0:
            path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(f"geocode {i}/{len(rows)}", flush=True)
        time.sleep(GSI_INTERVAL)
    path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache


def get_xml(kind, bid, missing):
    dest = OUT / "xml" / kind / f"{bid}.xml"
    if dest.exists() and dest.stat().st_size > 0:
        return
    q = urllib.parse.urlencode({"data": kind, "type": "xml", "id": bid})
    try:
        body, ctype = fetch(f"{KJ}refer/?{q}")
    except Exception as e:  # noqa: BLE001
        missing.append(f"{kind}\t{bid}\t{e}")
        return
    finally:
        time.sleep(KJ_INTERVAL)
    if "xml" not in ctype.lower():
        missing.append(f"{kind}\t{bid}\tcontent-type={ctype}")
        return
    dest.write_bytes(body)  # Shift_JIS のまま保存する


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "xml" / "boring").mkdir(parents=True, exist_ok=True)
    (OUT / "xml" / "soiltest").mkdir(parents=True, exist_ok=True)

    rows = search_all()
    geo = geocode(rows)
    city = [r for r in rows if geo[str(r["id"])]["muniCd"] in FUKUOKA_WARDS]

    fields = ["id", "code", "latitude", "longitude", "muniCd", "ward", "lv01Nm",
              "project_name", "survey_name", "client_name",
              "has_boring_xml", "has_soiltest_xml"]
    with (OUT / "borings.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in city:
            g = geo[str(r["id"])]
            w.writerow({
                **{k: r.get(k) for k in fields if k in r},
                "muniCd": g["muniCd"], "ward": FUKUOKA_WARDS[g["muniCd"]], "lv01Nm": g["lv01Nm"],
                "has_boring_xml": int((r.get("boring_xml_url") or 0) > 0),
                "has_soiltest_xml": int((r.get("soiltest_xml_url") or 0) > 0),
            })

    targets = city
    if "--around" in sys.argv:
        around = [r for r in rows if geo[str(r["id"])]["muniCd"] not in FUKUOKA_WARDS]
        with (OUT / "borings_around.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in around:
                g = geo[str(r["id"])]
                w.writerow({
                    **{k: r.get(k) for k in fields if k in r},
                    "muniCd": g["muniCd"], "ward": g["muniCd"], "lv01Nm": g["lv01Nm"],
                    "has_boring_xml": int((r.get("boring_xml_url") or 0) > 0),
                    "has_soiltest_xml": int((r.get("soiltest_xml_url") or 0) > 0),
                })
        targets = city + around
    missing = []
    for i, r in enumerate(targets, 1):
        if (r.get("boring_xml_url") or 0) > 0:
            get_xml("boring", r["id"], missing)
        if (r.get("soiltest_xml_url") or 0) > 0:
            get_xml("soiltest", r["id"], missing)
        if i % 50 == 0:
            print(f"xml {i}/{len(targets)}", flush=True)
    (OUT / "missing.txt").write_text("\n".join(missing) + ("\n" if missing else ""), encoding="utf-8")

    today = datetime.date.today().isoformat()
    (OUT / "SOURCE.txt").write_text(
        "出典: 国土地盤情報検索サイト「KuniJiban」の地盤情報"
        "（国土交通省・国立研究開発法人土木研究所・国立研究開発法人港湾空港技術研究所）\n"
        "https://www.kunijiban.pwri.go.jp/\n"
        "利用規約: https://www.kunijiban.pwri.go.jp/jp/terms.html\n"
        "注意: 国土地盤情報センターで未検定のデータ。原本との照合はされていない。\n"
        f"市区町村の判定: 国土地理院 逆ジオコーダ（{GSI}）\n"
        f"検索範囲 BBOX(北,西,南,東): {BBOX}\n"
        f"取得日: {today}\n",
        encoding="utf-8",
    )
    print(f"search {len(rows)} 件 / 福岡市内 {len(city)} 件 / 取れなかった XML {len(missing)} 件")


if __name__ == "__main__":
    main()
