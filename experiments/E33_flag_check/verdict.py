"""E33：check.py の表と、地図・空中写真・柱状図の PDF を見た結果から、98 地点を 5 つに分ける。

使い方: uv run python experiments/E33_flag_check/verdict.py
入力:   results/check.csv（check.py）、maps/*.png（render.py。目で見た工事は下の SEEN）
出力:   results/verdict.csv（地点ごとの分類・理由・直した緯度経度）、results/verdict_summary.json

分類（上から順に当てはめる）:
  1 位置を直す      柱状図の PDF に書かれた緯度が 10′ ずれている（書き間違い）。10′ 直すと、逆ジオコーダの町名が
                    柱状図の住所と合い、5 m 標高との差が 2.1 m 以内になる。FIX の 2 地点。
  2 標高が仮の基準  孔口標高が 0.5 m 未満で、その位置の 5 m 標高が 10 m 以上（K.B.M など、現場で決めた基準からの高さ）。
                    支持層の深さは孔口からの深さなので、位置が合っていれば使える。
  3 位置が住所の点  福岡市の柱状図で緯度経度が無く、住所から位置を決めた地点（pos=address）。位置の誤差が数百 m ある。
  4 地面が変わった  位置は工事の線や住所と合うが、孔の場所が道路の盛土・切土・橋・造成地・斜面で、5 m 標高（今の地面）が
                    調査のときの孔口と違う。国土地盤情報の孔は、同じ工事の合っている孔と同じ線の上にある（SEEN の工事は目で確かめた）。
                    福岡市の孔は、住所が合い、1 km 以内で 5 m 標高が孔口標高と 1 m 以内で合う点が 150 m 以内にある。
  5 分からない      上のどれでもない（OTHER に理由）。
"""
import csv
import json
from collections import Counter
from pathlib import Path

H = Path(__file__).resolve().parent
FIX = {"city_16e24a75": (33 + 36 / 60 + 10.4 / 3600, 130 + 26 / 60 + 2.9 / 3600, "PDF は北緯 33°26′10.4″。33°36′ に直すと吉塚八丁目、5 m 標高 3.07 m（孔口 2.88 m）"),
       "city_ea46651d": (33 + 39 / 60 + 29.4 / 3600, 130 + 26 / 60 + 35.7 / 3600, "PDF は北緯 33°29′29.4″。33°39′ に直すと香椎駅前一丁目、5 m 標高 2.11 m（孔口 4.15 m）")}
SEEN = {"福岡202号今宿道路地質調査業務": "拾六町 IC の盛土・周船寺 IC 脇の切土", "福岡運輸支局(R3)敷地調査業務": "アイランドシティの造成中の土地（隣の孔は +0.3 m）",
        "一般国道202号今宿道路飯氏地区地質調査": "周船寺 IC の西、道路の線の上", "今宿バイパス青木地区地質調査業務": "長垂山の切通しと今宿 IC の道路の線の上",
        "福岡3号博多バイパス2工区道路実施設計業務": "香椎駅東の国道 3 号（切土と盛土）", "一般国道202号今宿バイパス(女原地区)地質調査": "周船寺 IC の切土の脇",
        "福岡202号那珂川橋外1件地質調査業務": "那珂川の上の都市高速の橋", "福岡外環状道路樋井川橋外3橋地質調査業務": "都市高速環状線の線の上",
        "一般国道202号今宿バイパス(徳永地区)地質調査委託業務": "周船寺 IC 脇の切土"}
OTHER = {"福岡視力障害センター(11)敷地調査業務": "4 孔とも 5 m 標高より 14〜15 m 高い。近くに比べる孔が無く、砂丘を削ったのか基準の違いか決められない",
         "中央ふ頭地区地質調査業務委託": "埋立地で孔口 9.7〜9.9 m、5 m 標高 1.9〜2.1 m。1 km 以内に孔口標高と合う点が無い",
         "「国史跡福岡城跡」上之橋御門北側(2号濠側)石垣地質調査業務委託": "住所は城内だが、位置は約 500 m 南の赤坂・警固の境"}


def main():
    rows = list(csv.DictReader((H / "results/check.csv").open(encoding="utf-8")))
    proj = {r["site"]: r["project"] for r in csv.DictReader((H.parents[1] / "data/derived/sites.csv").open(encoding="utf-8"))}
    out = []
    for r in rows:
        p = proj[r["site"]]
        h, dem = float(r["h"]), float(r["dem"])
        lat = lon = ""
        if r["site"] in FIX:
            c, why = "1 位置を直す", FIX[r["site"]][2]
            lat, lon = round(FIX[r["site"]][0], 6), round(FIX[r["site"]][1], 6)
        elif h < 0.5 and dem >= 10:
            c, why = "2 標高が仮の基準", f"孔口標高 {r['h_text'] or h}、5 m 標高 {dem}"
        elif r["pos"] == "address":
            c, why = "3 位置が住所の点", f"住所 {r['addr']} から位置を決めた"
        elif p in OTHER:
            c, why = "5 分からない", OTHER[p]
        elif r["src"] == "kuni":
            c, why = "4 地面が変わった", ("地図で確かめた：" + SEEN[p]) if p in SEEN else f"同じ工事の孔 {r['proj_n']} の差の中央値 {r['proj_diff_med']} m、同じ線の上"
        elif r["addr_ok"] == "1" and r["near_m"] and float(r["near_m"]) <= 150:
            c, why = "4 地面が変わった", f"住所が合い、{r['near_m']} m 先に孔口標高と合う地面がある（斜面・造成・道路・川岸）"
        else:
            c, why = "5 分からない", "住所か標高の手がかりが合わない"
        out.append({"site": r["site"], "分類": c, "理由": why, "project": p, "孔口標高": h, "5m標高": dem, "差": r["diff"],
                    "直した緯度": lat, "直した経度": lon})
    with (H / "results/verdict.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    s = {"定義": __doc__.strip(), "地点": len(out), "分類": dict(sorted(Counter(x["分類"] for x in out).items())),
         "地図で目で確かめた工事": len(SEEN) + len(OTHER)}
    (H / "results/verdict_summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in s.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
