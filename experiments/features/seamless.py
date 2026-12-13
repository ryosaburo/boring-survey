"""産総研の 20 万分の 1 日本シームレス地質図 V2 の凡例を、地点ごとに取る（E09）。

使い方: uv run python experiments/features/seamless.py
出力:   data/derived/seamless_cache.json（地点ごとの API の答え）、data/derived/seamless_features.csv
API:    https://gbank.gsj.jp/seamless/v2/api/1.2/legend.json?point=<緯度>,<経度>（0.2 秒あけて引く）
利用条件: 政府標準利用規約（第 2.0 版）準拠。出典を書けば改変を含めて二次利用できる（https://gbank.gsj.jp/seamless/agreement.html）。
  出典の例: 産総研地質調査総合センター，20万分の1日本シームレス地質図V2（https://gbank.gsj.jp/seamless/）。
特徴（地点が 5 つ以上ある値だけワンホット。ほかは other）:
  sg_age_<時代>   formationAge_ja の先頭の語をまとめたもの（完新世・後期更新世・中期更新世・前期更新世・新第三紀・古第三紀・白亜紀・ほか）
  sg_lith_<岩相>  lithology_ja
  sg_quat         第四紀の地層なら 1
"""
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D  # noqa: E402

URL = "https://gbank.gsj.jp/seamless/v2/api/1.2/legend.json?point={lat},{lon}"
AGES = ["完新世", "後期更新世", "中期更新世", "前期更新世", "新第三紀", "古第三紀", "白亜紀", "ジュラ紀"]


def age_of(s):
    for a in AGES:
        if a in s:
            return a
    return "ほか"


def main():
    cache_p = D / "seamless_cache.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    n_new = 0
    for r in S:
        key = f"{float(r['lat']):.5f},{float(r['lon']):.5f}"
        if key in cache:
            continue
        try:
            with urllib.request.urlopen(URL.format(lat=r["lat"], lon=r["lon"]), timeout=30) as resp:
                cache[key] = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, json.JSONDecodeError) as e:
            cache[key] = {"error": str(e)}
        n_new += 1
        time.sleep(0.2)
        if n_new % 100 == 0:
            cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(n_new, flush=True)
    cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    vals = {r["site"]: cache[f"{float(r['lat']):.5f},{float(r['lon']):.5f}"] for r in S}
    ages = Counter(age_of((v.get("formationAge_ja") or "")) for v in vals.values())
    liths = Counter((v.get("lithology_ja") or "") for v in vals.values())
    keep_a = [a for a, n in ages.items() if n >= 5]
    keep_l = sorted(l for l, n in liths.items() if n >= 5 and l)
    rows = []
    for r in S:
        v = vals[r["site"]]
        a, l = age_of((v.get("formationAge_ja") or "")), (v.get("lithology_ja") or "")
        row = {"site": r["site"], "sg_quat": int("第四紀" in (v.get("formationAge_ja") or ""))}
        for k in keep_a:
            row[f"sg_age_{k}"] = int(a == k)
        for i, k in enumerate(keep_l):
            row[f"sg_lith_{i}"] = int(l == k)
        row["sg_lith_other"] = int(l not in keep_l)
        rows.append(row)
    with (D / "seamless_features.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (D / "seamless_features_legend.json").write_text(json.dumps({"時代": dict(ages), "岩相（列の番号順）": keep_l, "岩相の数": dict(liths)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("新しく引いた", n_new, "時代", dict(ages), "岩相", liths.most_common(12))


if __name__ == "__main__":
    main()
