"""J-SHIS（防災科研）の表層地盤 250 m メッシュ（V4）の値を、地点ごとに取る（E07）。

使い方: uv run python experiments/features/jshis.py
出力:   data/derived/jshis_cache.json（メッシュコードごとの API の答え）、data/derived/jshis_features.csv
API:    https://www.j-shis.bosai.go.jp/map/api/sstrct/V4/meshinfo.geojson?position=<経度>,<緯度>&epsg=4326
        （0.2 秒あけて 1 つずつ引く。答えはキャッシュする）
特徴:
  js_avs   AVS30（地表から 30 m までの平均 S 波速度、m/s）
  js_arv   工学的基盤から地表までの最大速度の増幅率
  js_j_<コード>  微地形区分（JCODE）のワンホット（地点が 5 つ以上ある区分だけ。ほかは js_j_other）
利用条件: J-SHIS 利用規約（https://www.j-shis.bosai.go.jp/agreement）。加工した成果物は頒布できるが、
  販売を予定する場合は問い合わせが要る（第 5 条）。表層地盤データを引用するときは記述ファイル規約の参考文献を引く（第 4 条）。
注意: J-SHIS の表層地盤モデルは既存のボーリングも使って作られているので、答え合わせの孔の情報が間接に入っている
  可能性がある。ただし公開の製品で、使う場面でも同じ値が手に入る。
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

URL = "https://www.j-shis.bosai.go.jp/map/api/sstrct/V4/meshinfo.geojson?position={lon},{lat}&epsg=4326"


def mesh250(lat, lon):
    """1/4 地域メッシュ（250 m）のコード。"""
    p, a = divmod(lat * 60, 40)
    q, b = divmod(a, 5)
    r, c = divmod(b * 60, 30)
    s, d = divmod(c, 15)
    t, e = divmod(d, 7.5)
    u, f = divmod(lon - 100, 1)
    v, g = divmod(f * 60, 7.5)
    w, h = divmod(g * 60, 45)
    x, i = divmod(h, 22.5)
    y, j = divmod(i, 11.25)
    m3 = f"{int(p)}{int(u)}{int(q)}{int(v)}{int(r)}{int(w)}"
    m4 = int(s * 2 + x + 1)
    m5 = int(t * 2 + y + 1)
    return f"{m3}{m4}{m5}"


def main():
    cache_p = D / "jshis_cache.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    n_new = 0
    for r in S:
        lat, lon = float(r["lat"]), float(r["lon"])
        key = mesh250(lat, lon)
        if key in cache:
            continue
        try:
            with urllib.request.urlopen(URL.format(lon=lon, lat=lat), timeout=30) as resp:
                j = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:  # 海の上などデータの無いメッシュは 404
            j = {"status": f"HTTP {e.code}"}
        props = j["features"][0]["properties"] if j.get("status") == "Success" and j.get("features") else {}
        if props and props.get("meshcode") != key:
            print("メッシュコードが合わない", key, props.get("meshcode"))
        cache[key] = props
        n_new += 1
        time.sleep(0.2)
        if n_new % 100 == 0:
            cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(n_new, flush=True)
    cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    vals = {r["site"]: cache[mesh250(float(r["lat"]), float(r["lon"]))] for r in S}
    cnt = Counter(v.get("JCODE", "") for v in vals.values())
    keep = sorted(c for c, n in cnt.items() if n >= 5 and c)
    rows = []
    for r in S:
        v = vals[r["site"]]
        row = {"site": r["site"], "js_avs": v.get("AVS", ""), "js_arv": v.get("ARV", "")}
        for c in keep:
            row[f"js_j_{c}"] = int(v.get("JCODE") == c)
        row["js_j_other"] = int(v.get("JCODE") not in keep)
        rows.append({k: ("" if x in ("-", None) else x) for k, x in row.items()})
    with (D / "jshis_features.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    names = {v.get("JCODE"): v.get("JNAME") for v in vals.values()}
    print("新しく引いた", n_new, "メッシュ", len(cache), "微地形区分", {f"{c} {names.get(c)}": n for c, n in cnt.most_common()})


if __name__ == "__main__":
    main()
