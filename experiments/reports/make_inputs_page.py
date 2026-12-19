"""推定に入れたデータ（ボーリング・地形・産総研の層）を、実物の例と地図で見るページを作る。

使い方: uv run python experiments/reports/make_inputs_page.py   （先に experiments/reports/make_map_page.py の材料がそろっていること）
入力:   data/derived/sites.csv、data/artifacts/福岡市地質データ_*/boreholes.json、data/derived/kuni_spt.csv、kuni_layers.csv、
        data/derived/terrain_features.csv、gsj_features_r20.csv、map_grid.csv、data/gsj/strata_2013.csv、
        data/derived/base_fukuoka.geojson、data/derived/page_img/<例の PDF>-1.png、data/gsi/tiles（陰影）
出力:   data/artifacts/inputs/{index.html, data.json, prof.json, shade.webp, pdf.webp}、
        experiments/reports/inputs_page_numbers.json（ページに載せた数の定義と値）

図の主張: 推定に入れた 3 種類のデータが、福岡市のどこにどれだけあるかを同じ地図で見せ、地点を押すとその地点の実物
  （層と N 値、地形、産総研の層の深さ）を見せる。
図が数えるもの:
  ボーリングの点  1 点 = 1 本のボーリング。色はデータの出どころと、学習に使ったか。
  地形の格子      1 マス = 250 m 格子の 1 点。色は地形の分類（自然地形）または 5 m 標高。
  産総研の点      1 点 = 産総研の表の 1 孔。色はその孔での沖積層の底の深さ（孔口から m、沖積層の値がある孔だけ）。
学習に使った = sites.csv の use=1 かつ flag_elev=0（experiments/lib/common.py の load と同じ）。
"""
import csv
import glob
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "reports"))
from make_map_page import hillshade  # noqa: E402

D = ROOT / "data" / "derived"
OUT = ROOT / "data" / "artifacts" / "inputs"
EXAMPLE = "02abb1cd"  # 例に見せる福岡市の柱状図（手書きでない・位置が書かれている・支持層に届いた 1 本）


def f(x, nd=2):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else round(v, nd)


def status(r):
    if r["use"] != "1":
        return "out"
    return "flag" if r["flag_elev"] == "1" else "use"


def main():
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]
    T = {r["site"]: r for r in csv.DictReader((D / "terrain_features.csv").open(encoding="utf-8"))}
    GF = {r["site"]: r for r in csv.DictReader((D / "gsj_features_r20.csv").open(encoding="utf-8"))}

    def landform(t, pre):
        return next((k[len(pre):] for k, v in t.items() if k.startswith(pre) and v == "1"), "") if t else ""

    sites = []
    for r in S:
        t, g = T.get(r["site"]), GF.get(r["site"])
        sites.append({
            "id": r["site"], "lat": f(r["lat"], 5), "lon": f(r["lon"], 5), "src": r["src"], "city": int(r["in_city"]),
            "st": status(r), "why": r["exclude_reason"] if r["use"] != "1" else ("標高のずれ 5 m 以上" if r["flag_elev"] == "1" else ""),
            "name": r["name"], "year": r["survey_year"], "elev": f(r["elev_m"]), "dem": f(r["dem_m"]), "depth": f(r["total_depth_m"]),
            "z": f(r["n50_depth_m"]), "reached": int(r["n50_reached"] or 0),
            "t": {"elev": f(t["elev"]), "rel500": f(t["rel_500"]), "slope": f(t["slope"]), "lf": landform(t, "lf_"), "lfa": landform(t, "lfa_")} if t else None,
            "g": {k: f(g[k]) for k in ("gs_alluvium_depth", "gs_upper_pleist_depth", "gs_bedrock_depth", "gs_alluvium_d1", "gs_n500")} if g else None,
        })

    # 層と N 値（地点を押したときに出す）
    prof = defaultdict(lambda: {"l": [], "n": []})
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    city = {b["id"]: b for b in json.loads(rel.read_text(encoding="utf-8"))}
    for i, b in city.items():
        p = prof["city_" + i]
        p["l"] = [[f(x["bottom_m"]), x.get("soil") or ""] for x in b["layers"] if x.get("bottom_m") is not None]
        p["n"] = [[f(s["depth_m"]), s["n_value"]] for s in b["spt"] if s.get("depth_m") is not None and s.get("n_value") is not None]
    for r in csv.DictReader((D / "kuni_spt.csv").open(encoding="utf-8")):
        if r["depth_m"] and r["blows"]:
            prof[r["site"]]["n"].append([f(r["depth_m"]), f(r["blows"], 0)])
    for r in csv.DictReader((D / "kuni_layers.csv").open(encoding="utf-8")):
        prof[r["site"]]["l"].append([f(r["bottom_m"]), r["soil"]])
    keep = {s["id"] for s in sites}
    prof = {k: v for k, v in prof.items() if k in keep}

    # 地形の格子
    grid = [[f(g["lat"], 5), f(g["lon"], 5), f(g["elev"], 1), g["landform"]] for g in csv.DictReader((D / "map_grid.csv").open(encoding="utf-8"))]

    # 産総研の孔：沖積層の底の深さ（孔口標高 − 沖積層の底の標高、コード 0 の孔だけ）
    gsj, gsj_n = [], 0
    for r in csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")):
        gsj_n += 1
        top = f(r["elev_top"])
        al = f(r["沖積層"]) if r["沖積層_code"] == "0" else None
        bed_col = "第三系堆積岩" if r["第三系堆積岩"] else "花崗岩"
        bed = f(r[bed_col]) if r[bed_col + "_code"] == "0" else None
        gsj.append([f(r["lat"], 5), f(r["lon"], 5), r["id"], top, f(r["length_m"]),
                    round(top - al, 1) if (top is not None and al is not None) else None,
                    round(top - bed, 1) if (top is not None and bed is not None) else None])
    gsj_cols = list(next(csv.reader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8"))))
    gsj_example = next(r for r in csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8"))
                       if r["沖積層_code"] == "0" and r["第三系堆積岩_code"] == "0")

    # 例の柱状図（PDF の 1 ページ目の画像と、読み取った値）
    im = Image.open(D / "page_img" / f"{EXAMPLE}-1.png").convert("RGB")
    im = im.resize((1100, round(im.height * 1100 / im.width)))
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=72)
    b = city[EXAMPLE]
    ex = {k: b.get(k) for k in ("source_title", "survey_name", "boring_name", "location_text", "lat_text", "lon_text", "lat", "lon",
                                "survey_period", "elevation_text", "elevation_m", "total_depth_m", "groundwater_text", "source_url")}
    ex["layers"] = [{k: x.get(k) for k in ("top_m", "bottom_m", "soil", "color")} for x in b["layers"]]
    ex["spt"] = [{k: s.get(k) for k in ("depth_m", "blows_10cm", "n_value", "penetration_cm")} for s in b["spt"]]
    ex["site"] = "city_" + EXAMPLE

    cnt = Counter((s["src"], s["city"], s["st"]) for s in sites)
    nums = {
        "地図に描いたボーリング（位置のある地点）": len(sites),
        "出どころ・市内か・使い方ごとの数（src, in_city, st）": {f"{a},{c},{st}": n for (a, c, st), n in sorted(cnt.items())},
        "学習に使った地点": sum(s["st"] == "use" for s in sites),
        "うち福岡市内": sum(s["st"] == "use" and s["city"] for s in sites),
        "うち福岡市の柱状図": sum(s["st"] == "use" and s["src"] == "city" for s in sites),
        "うち国の地盤情報で市内": sum(s["st"] == "use" and s["src"] == "kuni" and s["city"] for s in sites),
        "うち周りの市町": sum(s["st"] == "use" and not s["city"] for s in sites),
        "学習に使った地点のうち支持層に届いた地点": sum(s["st"] == "use" and s["reached"] for s in sites),
        "標高のずれ 5 m 以上で除いた地点": sum(s["st"] == "flag" for s in sites),
        "そのほかの理由で除いた地点（位置のある地点のみ）": sum(s["st"] == "out" for s in sites),
        "層と N 値のある地点": len(prof),
        "地形の格子の点": len(grid),
        "産総研の孔": gsj_n,
        "うち沖積層の底の値がある孔": sum(g[5] is not None for g in gsj),
        "地形の分類ごとの格子の点の数": dict(Counter(g[3] for g in grid).most_common()),
    }
    (ROOT / "experiments" / "reports" / "inputs_page_numbers.json").write_text(
        json.dumps({"定義": __doc__.strip(), "値": nums}, ensure_ascii=False, indent=1), encoding="utf-8")

    img, bounds = hillshade()
    base = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "shade.webp").write_bytes(img)
    (OUT / "pdf.webp").write_bytes(buf.getvalue())
    data = {"sites": sites, "grid": grid, "gsj": gsj, "gsjCols": gsj_cols, "gsjEx": gsj_example, "ex": ex,
            "base": base, "bounds": bounds, "n": nums}
    (OUT / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    (OUT / "prof.json").write_text(json.dumps(prof, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    (OUT / "index.html").write_text(Path(__file__).with_name("inputs_page.html").read_text(encoding="utf-8"), encoding="utf-8")
    print(json.dumps(nums, ensure_ascii=False, indent=1))
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main()
