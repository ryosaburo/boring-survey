"""柱状図ビューアと地図のページ用データを組み立てる（data/artifacts/viewer/）。

使い方: python3 scripts/build_viewer.py
入力:
  data/derived/city_points.csv          福岡市の 446 件（分類・位置）
  data/kunijiban/borings.csv            KuniJiban の福岡市内の地点
  data/derived/sample10.csv             読み取りを試した 10 件
  data/derived/claude_extract/*.json    Claude（Opus 5.5）が画像から読み取った結果
  data/derived/extract_check.csv        A 系統の文字層との突き合わせ
  data/derived/sample_img/*_view-1.jpg  表示用の画像
  data/derived/base_fukuoka.geojson     市区町村界
出力: data/artifacts/viewer/{points.json, samples.json, base.geojson, img/*.jpg}
"""
import csv
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "derived"
OUT = ROOT / "data" / "artifacts" / "viewer"


def main():
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    ex = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (D / "claude_extract").glob("*.json")}

    points = []
    for r in csv.DictReader((D / "city_points.csv").open(encoding="utf-8")):
        key = r["filename"][:8]
        lat, lon, loc = r["lat"], r["lon"], r["loc_source"]
        e = ex.get(key)
        if not lat and e and e.get("lat") and e.get("lon"):
            lat, lon, loc = e["lat"], e["lon"], "claude_vision"
        points.append({
            "s": "city", "id": key, "name": r["name"], "cls": r["class"], "year": r["year"],
            "url": r["url"], "lat": float(lat) if lat else None, "lon": float(lon) if lon else None,
            "loc": loc, "sample": key in ex,
        })
    kj_csv = ROOT / "data" / "kunijiban" / "borings.csv"
    if kj_csv.exists():
        for r in csv.DictReader(kj_csv.open(encoding="utf-8")):
            points.append({
                "s": "kj", "id": r["id"], "code": r["code"], "name": r["survey_name"] or r["project_name"],
                "client": r["client_name"], "ward": r["ward"],
                "lat": float(r["latitude"]), "lon": float(r["longitude"]),
                "xml": int(r["has_boring_xml"]), "loc": "kunijiban",
            })
    (OUT / "points.json").write_text(json.dumps(points, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    checks = {}
    if (D / "extract_check.csv").exists():
        for r in csv.DictReader((D / "extract_check.csv").open(encoding="utf-8")):
            checks.setdefault(r["file"], []).append(r)
    samples = []
    for r in csv.DictReader((D / "sample10.csv").open(encoding="utf-8")):
        key = r["filename"][:8]
        cls_now = next(p["cls"] for p in points if p["s"] == "city" and p["id"] == key)
        shutil.copyfile(D / "sample_img" / f"{key}_view-1.jpg", OUT / "img" / f"{key}.jpg")
        samples.append({"id": key, "name": r["name"], "url": r["url"], "cls": cls_now,
                        "extract": ex.get(key), "check": checks.get(key, [])})
    order = {"A": 0, "B": 1, "C": 2}
    samples.sort(key=lambda s: (order[s["cls"]], s["id"]))
    (OUT / "samples.json").write_text(json.dumps(samples, ensure_ascii=False), encoding="utf-8")
    shutil.copyfile(D / "base_fukuoka.geojson", OUT / "base.geojson")
    n_city = sum(1 for p in points if p["s"] == "city" and p["lat"])
    n_kj = sum(1 for p in points if p["s"] == "kj")
    print(f"city 位置あり {n_city}/446, KuniJiban {n_kj}, samples {len(samples)}")


if __name__ == "__main__":
    main()
