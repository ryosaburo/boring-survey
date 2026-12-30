"""位置の無い福岡市の柱状図（77 孔・37 工事）に、施設名か住所から位置の候補を付ける。
使い方: uv run python experiments/reports/coords_fill/lookup.py
入力:   data/derived/boring.db（lat が空の city の孔）、data/derived/claude_extract/*.json（location_text）
出力:   experiments/reports/coords_fill/candidates.csv（工事ごとの候補。人が確かめてから db/coords_manual.csv へ）
引き方: OpenStreetMap の Nominatim（1 秒に 1 回まで）。QUERIES の順に試し、福岡市の範囲で最初に当たったものを候補にする。
"""
import csv, json, sqlite3, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).parent
CACHE = OUT / "nominatim_cache.json"
UA = {"User-Agent": "boring-survey-research/0.1"}
# 工事ごとの問い合わせ（施設名を先に、住所を後に）
# 工事ごとの問い合わせ：(問い合わせ, 当たりとみなすのに OSM の名前に含まれるべき語 / None なら町丁目・大字の当たりならよい)
QUERIES = {
    "「市道博多駅前10号線に設置する門」新築工事地質調査業務委託": [("博多駅前1丁目 福岡市", "博多駅前一丁目")],
    "下原824号線地質調査委託": [("下原2丁目 福岡市東区", "下原二丁目")],
    "主要地方道大野城二丈線橋梁検討業務委託": [("曰佐五丁目 福岡市南区", "曰佐五丁目"), ("曰佐 福岡市南区", "曰佐")],
    "今宿公民館改築地質調査委託": [("今宿公民館 福岡市西区", "今宿公民館"), ("今宿町 福岡市西区", "今宿町")],
    "今津公民館改築工事地質調査委託": [("今津公民館 福岡市西区", "今津公民館"), ("今津 福岡市西区", "今津")],
    "元岡中学校校舎増築工事地質調査委託": [("福岡市立元岡中学校", "元岡中学校"), ("田尻 福岡市西区", "田尻")],
    "元岡公民館改築工事地質調査委託": [("元岡公民館 福岡市西区", "元岡公民館"), ("太郎丸1丁目 福岡市西区", "太郎丸一丁目")],
    "元岡小学校校舎増築工事地質調査委託": [("福岡市立元岡小学校", "元岡小学校"), ("田尻 福岡市西区", "田尻")],
    "千里納骨堂改築工事地質調査": [("千里 福岡市西区", "千里")],
    "地下鉄3号線地質調査業務委託": [("祇園駅 福岡市", "祇園")],
    "地盤改良に伴う土質調査": [("今宿町 福岡市西区", "今宿町")],
    "城浜小学校エレベーター設置その他工事地質調査業務委託": [("福岡市立城浜小学校", "城浜小学校"), ("城浜団地 福岡市東区", "城浜")],
    "壱岐公民館・老人いこいの家複合施設改築工事地質調査業務委託": [("壱岐公民館 福岡市西区", "壱岐公民館"), ("拾六町 福岡市西区", "拾六町")],
    "壱岐地区中学校地質調査委託": [("福岡市立壱岐丘中学校", "壱岐丘中学校"), ("羽根戸 福岡市西区", "羽根戸")],
    "大池公民館増築工事地質調査業務委託": [("寺塚2丁目 福岡市南区", "寺塚二丁目")],
    "姪浜地区遊歩道便所その他新築工事地質調査委託": [],  # 「姪浜地先」だけで、浜のどこか分からない。置かない
    "姪浜旅客待合所新築地質調査委託": [("姪浜渡船場 福岡市", "姪浜渡船場")],
    "市立香椎保育所改築工事地質調査業務委託": [("香椎駅前2丁目 福岡市東区", "香椎駅前二丁目")],
    "市道名子1255号線外3線道路地質調査委託": [("名子1丁目 福岡市東区", "名子一丁目")],
    "早良区中学校校舎増築その他工事地質調査業務委託": [("福岡市立百道中学校", "百道中学校"), ("百道3丁目 福岡市早良区", "百道三丁目")],
    "有田地区小学校地質調査委託": [("福岡市立有田小学校", "有田小学校"), ("有田 福岡市早良区", "有田")],
    "樋井川地内(観音橋)橋梁設計委託": [("観音橋 福岡市", "観音橋")],
    "次源田池地質調査業務委託": [("筑紫丘2丁目 福岡市南区", "筑紫丘二丁目")],
    "浜崎今津漁港高度利用活性化対策事業簡易係留施設土質調査委託": [("浜崎今津漁港 福岡市", "浜崎今津漁港")],
    "福岡市立玄界診療所新築工事地質調査委託": [("玄界診療所 福岡市", "玄界診療所"), ("玄界島 福岡市", "玄界島")],
    "福岡高速道路地質調査業務": [("香椎浜ふ頭2丁目 福岡市東区", "香椎浜ふ頭二丁目")],
    "西区羽根戸地内防火水槽撤去設置工事": [("羽根戸 福岡市西区", "羽根戸")],
    "警固中学校地質調査委託": [("福岡市立警固中学校", "警固中学校"), ("赤坂2丁目 福岡市中央区", "赤坂二丁目")],
    "赤坂公民館・老人いこいの家複合施設改築工事地質調査業務委託": [("赤坂公民館 福岡市中央区", "赤坂公民館"), ("赤坂2丁目 福岡市中央区", "赤坂二丁目")],
    "都市基盤周船寺川(周船寺橋)地質調査業務委託": [("周船寺橋 福岡市", "周船寺橋")],
    "雁の巣レクリエーションセンター全天候型多目的グラウンド新築工事地質調査業務委託": [("雁の巣レクリエーションセンター 福岡市", "雁ノ巣レクリエーションセンター")],
    "雁の巣レクリエーションセンター全天候型多目的グラウンド新築工事地質業務委託": [("雁の巣レクリエーションセンター 福岡市", "雁ノ巣レクリエーションセンター")],
    "雑餉隈連立の地質調査": [("雑餉隈駅 福岡市", "雑餉隈")],
    "香椎跨線人道橋地質調査業務委託": [("香椎駅東1丁目 福岡市東区", "香椎駅東一丁目")],
    "香椎駅周辺土地区画整理事業土質調査等業務委託": [("香椎駅前2丁目 福岡市東区", "香椎駅前二丁目")],
    "高取公民館・老人いこいの家複合施設改築工事地質調査業務委託": [("高取公民館 福岡市早良区", "高取公民館")],
    "高宮浄水場高所配水池地質調査業務委託": [("高宮浄水場", "高宮浄水場"), ("大池2丁目 福岡市南区", "大池二丁目")],
}


def nominatim(q, cache):
    if q in cache:
        return cache[q]
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "jsonv2", "limit": 3, "countrycodes": "jp", "viewbox": "130.0,33.75,130.6,33.4", "bounded": 1})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        res = json.loads(r.read())
    time.sleep(1.2)
    cache[q] = [{"lat": float(x["lat"]), "lon": float(x["lon"]), "name": x.get("display_name", ""), "type": x.get("type", ""),
                 "class": x.get("category", x.get("class", ""))} for x in res]
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache[q]


def main():
    con = sqlite3.connect(ROOT / "data/derived/boring.db")
    rows = con.execute("select borehole_id, project_key from boreholes where source_id='city' and lat is null").fetchall()
    proj = {}
    for bid, pk in rows:
        proj.setdefault(pk, []).append(bid)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    out = []
    for pk, ids in sorted(proj.items()):
        hit, used = None, ""
        for q, must in QUERIES.get(pk, []):
            FAC = ("公民館", "学校", "駅", "橋", "漁港", "浄水場", "渡船場", "センター", "診療所", "祇園", "雑餉隈")
            place_only = not any(k in must for k in FAC)  # 町丁目・大字で探すときは、施設ではなく地名の点だけ
            r = [x for x in nominatim(q, cache) if must in x["name"].split(",")[0] and "福岡市" in x["name"]
                 and (not place_only or x["class"] in ("place", "boundary"))]
            if r:
                hit, used = r[0], q
                break
        out.append({"project": pk, "n_holes": len(ids), "ids": " ".join(ids), "query": used,
                    "lat": round(hit["lat"], 6) if hit else "", "lon": round(hit["lon"], 6) if hit else "",
                    "level": ("施設" if hit["class"] in ("amenity", "leisure", "railway", "man_made", "landuse") else "町丁目・大字") if hit else "", "osm_type": f'{hit["class"]}/{hit["type"]}' if hit else "", "osm_name": hit["name"][:80] if hit else ""})
        print(len(ids), pk[:30], "→", out[-1]["osm_type"], out[-1]["osm_name"][:50])
    with (OUT / "candidates.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader(); w.writerows(out)
    print("当たった工事", sum(1 for o in out if o["lat"] != ""), "/", len(out))


if __name__ == "__main__":
    main()
