"""いまのいちばんのモデルが、どんな地点で誤差が大きいかのページ。

使い方: uv run python experiments/reports/make_error_page.py [--run E30/avg3_xp]
入力:   experiments/E12_error_analysis/results/analysis_<run>.json と sites_<run>.csv（E12 の run.py が作る）、
        data/derived/sites.csv（緯度・経度・名前）
出力:   experiments/reports/error_page.html
数えるもの: dev の 571 地点（福岡市内・支持層に届いた・標高のずれなし）。1 地点 = 1 点。
        偏り = 場所で分けた交差検証 5 回の推定の平均 − 本当の深さ（m）。MAE = 5 回の誤差の絶対値の平均の、地点の平均。
"""
import argparse
import csv
import html
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E12 = ROOT / "experiments/E12_error_analysis/results"
OUT = ROOT / "experiments/reports/error_page.html"


def bars(groups, order, maxv=12):
    rows = []
    for k, lab in order:
        g = groups[k]
        m, b = g["MAE"], g["偏り（推定 − 本当）"]
        w = 100 * abs(b) / maxv
        side = f'left:50%;width:{w / 2:.1f}%' if b >= 0 else f'left:{50 - w / 2:.1f}%;width:{w / 2:.1f}%'
        col = "#c4462b" if b >= 0 else "#2a6fb0"
        rows.append(f'<tr><td>{html.escape(lab)}</td><td class=n>{g["地点"]}</td><td class=n>{m:.2f}</td>'
                    f'<td class=bar><div class=axis></div><div class=b style="{side};background:{col}"></div></td><td class=n>{b:+.2f}</td></tr>')
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="E30/avg3_xp")
    a = ap.parse_args()
    tag = a.run.replace("/", "_")
    A = json.loads((E12 / f"analysis_{tag}.json").read_text(encoding="utf-8"))
    S = {r["site"]: r for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8"))}
    pts = []
    for r in csv.DictReader((E12 / f"sites_{tag}.csv").open(encoding="utf-8")):
        s = S[r["site"]]
        pts.append([round(float(s["lat"]), 5), round(float(s["lon"]), 5), float(r["z"]), float(r["pred"]), float(r["bias"]),
                    r["lf"], int(r["soft"] == "1")])
    X = A["本当の深さの帯 × 支持層の下の柔らかい層"]
    order = [("10 m 以下・柔らかい層なし", "10 m 以下・下に柔らかい層なし"), ("10 m 以下・柔らかい層あり", "10 m 以下・下に柔らかい層あり"),
             ("10〜20 m・柔らかい層なし", "10〜20 m・下に柔らかい層なし"), ("10〜20 m・柔らかい層あり", "10〜20 m・下に柔らかい層あり"),
             ("20 m 超・柔らかい層なし", "20 m 超・下に柔らかい層なし"), ("20 m 超・柔らかい層あり", "20 m 超・下に柔らかい層あり")]
    L = A["本当の深さの帯 × 地形の分類"]
    lf_rows = sorted([(k, v) for k, v in L.items() if v["地点"] >= 10], key=lambda kv: -kv[1]["MAE"])
    lf_order = [(k, k) for k, _ in lf_rows]
    near = A["近い孔どうしの深さの差"]
    share = A["誤差の合計の内訳（帯ごとの絶対誤差の和 / 全体の和）"]
    B = A["本当の深さの帯"]
    sa, sn = X["10 m 以下・柔らかい層あり"], X["10 m 以下・柔らかい層なし"]
    deep = B["20 m 超"]
    top = A["外れの大きい地点（上位 20）"][:8]
    top_rows = "\n".join(
        f'<tr><td>{html.escape("".join(unicodedata.normalize("NFKC", c) if c.isalnum() else c for c in t["name"]).strip()[:40])}</td><td>{html.escape(t["lf"])}</td><td>{"あり" if t["soft"] == "1" else "なし"}</td>'
        f'<td class=n>{t["z"]:.1f}</td><td class=n>{t["pred"]:.1f}</td><td class=n>{t["bias"]:+.1f}</td><td class=n>{t["dmin"] * 1000:.0f}</td></tr>'
        for t in top)
    page = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>支持層の深さの推定：誤差の出る地点</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
body{{font-family:system-ui,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;color:#1d2433;background:#fff;line-height:1.7}}
main{{max-width:980px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:30px;line-height:1.35;margin:.2em 0 .4em}} h2{{font-size:21px;margin:1.8em 0 .4em;border-top:1px solid #dde;padding-top:1em}}
.sub{{color:#556;font-size:14px}} .claim{{background:#eef1f5;padding:10px 14px;border-radius:6px;font-size:14px}}
#map{{height:560px;border-radius:6px;margin-top:8px}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin-top:8px}} td,th{{padding:5px 8px;border-bottom:1px solid #e6e8ee;text-align:left}}
td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}} td.bar{{position:relative;width:38%}}
.axis{{position:absolute;left:50%;top:3px;bottom:3px;border-left:1px solid #889}} .b{{position:absolute;top:7px;height:12px;border-radius:3px}}
.legend{{font-size:13px;color:#445}} .sw{{display:inline-block;width:11px;height:11px;border-radius:50%;margin:0 4px 0 12px;vertical-align:-1px}}
.kpi{{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}} .kpi div{{border:1px solid #dde;border-radius:6px;padding:10px 14px;flex:1;min-width:200px}}
.kpi b{{font-size:24px;display:block}}
</style></head><body><main>
<div class=sub>福岡市の支持層（N 値 50）の深さの推定　いまのいちばんのモデルの誤差（2026-12-15）</div>
<h1>誤差は「浅い支持層の下に柔らかい層がある地点」と「支持層が 20 m より深い地点」に集まっていた</h1>
<p class=sub>数えたのは、テスト用に取り分けた地点を除いた {A["地点"]} 地点。場所で分けた交差検証 5 回で、その地点を学習に使わずに推定した値の平均と、本当の深さを比べた。全体の MAE は {A["MAE（地点ごとの 5 回の平均の平均）"]:.2f} m。</p>
<div class=kpi>
<div><b>{sa["MAE"]:.2f} m</b>10 m 以下で下に柔らかい層がある {sa["地点"]} 地点の MAE（推定が平均 {sa["偏り（推定 − 本当）"]:.1f} m 深い）</div>
<div><b>{deep["MAE"]:.2f} m</b>20 m より深い {deep["地点"]} 地点の MAE（推定が平均 {-deep["偏り（推定 − 本当）"]:.1f} m 浅い）</div>
<div><b>{sn["MAE"]:.2f} m</b>10 m 以下で下に柔らかい層がない {sn["地点"]} 地点の MAE</div>
</div>
<p>この 2 つの組（{sa["地点"]} ＋ {deep["地点"]} 地点、全体の {(sa["地点"] + deep["地点"]) / A["地点"] * 100:.0f}%）で、誤差の合計の {(sa["地点"] * sa["MAE"] + deep["地点"] * deep["MAE"]) / (A["地点"] * A["MAE（地点ごとの 5 回の平均の平均）"]) * 100:.0f}% を占めた。</p>

<h2>図 1　地点ごとの偏り（地図）</h2>
<div class=claim><b>この図の主張：</b>深く推定しすぎる地点（赤）は博多湾沿いの埋立地（東区の港とふ頭、西区の今津）に、浅く推定しすぎる地点（青）は西区の海沿い（今宿〜姪浜）と市の中心部（天神・博多）に多い。同じ地区の中でも赤と青が並ぶ。<br>
<b>数えているもの：</b>1 点が 1 地点。色は偏り（5 回の推定の平均 − 本当の深さ、m）。丸の半径は 3 ＋ 0.4 × 偏りの絶対値（m、20 m まで）ピクセル。点を押すと値が出る。</div>
<div class=legend><span class=sw style="background:#2a6fb0"></span>浅く推定（−5 m より浅い）<span class=sw style="background:#9fc0e0"></span>−5〜−2 m<span class=sw style="background:#c8c8c8"></span>±2 m 以内<span class=sw style="background:#f0a890"></span>+2〜+5 m<span class=sw style="background:#c4462b"></span>深く推定（+5 m より深い）</div>
<div id=map></div>

<h2>図 2　本当の深さの帯と、支持層の下の柔らかい層</h2>
<div class=claim><b>この図の主張：</b>10 m 以下でも下に柔らかい層があると深く推定しすぎ、20 m 超では柔らかい層の有無によらず浅く推定しすぎる。<br>
<b>数えているもの：</b>1 行が地点の組。棒は偏りの平均（m、右が深く推定、左が浅く推定、端は ±12 m）。「柔らかい層」は、N 値 50 に届いた深さより下で N 値 30 未満が出ること。</div>
<table><tr><th>組</th><th class=n>地点</th><th class=n>MAE</th><th>偏り</th><th class=n>偏り（m）</th></tr>
{bars(X, order)}</table>
<p>帯ごとの誤差の合計の割合は、10 m 以下 {share["10 m 以下"] * 100:.0f}%、10〜20 m {share["10〜20 m"] * 100:.0f}%、20 m 超 {share["20 m 超"] * 100:.0f}% であった。</p>

<h2>図 3　本当の深さの帯と地形の分類（10 地点以上の組、MAE の大きい順）</h2>
<div class=claim><b>この図の主張：</b>同じ地形の分類でも、深さの帯で偏りの向きが逆になる。地形の分類だけでは深い地点を見分けられていない。<br>
<b>数えているもの：</b>1 行が地点の組。地形の分類は地理院の地形分類（自然地形）。棒は偏りの平均（m）。</div>
<table><tr><th>組</th><th class=n>地点</th><th class=n>MAE</th><th>偏り</th><th class=n>偏り（m）</th></tr>
{bars(L, lf_order)}</table>

<h2>誤差の上位の地点の例</h2>
<p class=sub>選び方：誤差の絶対値（5 回の平均）の上位 8 地点。「近い学習の地点」は、その回の学習に使った市内の地点で一番近いものまでの距離（5 回の平均）。</p>
<table><tr><th>調査の名前</th><th>地形</th><th>下に柔らかい層</th><th class=n>本当（m）</th><th class=n>推定（m）</th><th class=n>偏り</th><th class=n>近い学習の地点（m）</th></tr>
{top_rows}</table>
<p>上位 8 地点のうち {sum(t["dmin"] <= 1.1 for t in top)} 地点は、一番近い学習の地点まで 1.1 km 以内にあった。近くに孔があっても、浅い固い層の下に柔らかい層がある地点や、すぐ近くで支持層が 20 m 以上深くなる地点では、推定が外れた。</p>

<h2>近い孔どうしでも深さは違う</h2>
<p>別の工事の孔の組で、50 m 以内の {near["別の工事・50 m 以内"]["組"]} 組の深さの差は平均 {near["別の工事・50 m 以内"]["差の平均（m）"]} m（中央値 {near["別の工事・50 m 以内"]["差の中央値（m）"]} m）、100 m 以内の {near["別の工事・100 m 以内"]["組"]} 組では平均 {near["別の工事・100 m 以内"]["差の平均（m）"]} m であった。すぐ近くの 1 本の深さをそのまま使っても、これだけの差が出る。</p>

<h2>ここから考えられる次の手</h2>
<ul>
<li>下に柔らかい層がある地点：「N 値 50 が下 3 m も続く最初の深さ」を支持層とする定義に変えると、薄い固い層で止まる地点が減る（定義を変えるかは決めてほしいこと）。</li>
<li>20 m より深い地点：近くの孔の深さの重み付き平均に引っぱられて浅くなる。深い谷筋や砂州の地点を見分ける特徴（谷の埋まった深さ、基盤の深さ）を探す。</li>
</ul>
<p class=sub>作り方：experiments/reports/make_error_page.py（数字は E12 の analysis_{tag}.json と sites_{tag}.csv）。背景の地図は地理院タイル（淡色）。</p>
</main>
<script>
const P={json.dumps(pts, ensure_ascii=False)};
const m=L.map('map').setView([33.6,130.38],11);
L.tileLayer('https://cyberjapandata.gsi.go.jp/xyz/pale/{{z}}/{{x}}/{{y}}.png',{{maxZoom:17,attribution:'地理院タイル'}}).addTo(m);
function col(b){{return b<-5?'#2a6fb0':b<-2?'#9fc0e0':b<=2?'#c8c8c8':b<=5?'#f0a890':'#c4462b'}}
P.sort((a,b)=>Math.abs(a[4])-Math.abs(b[4])).forEach(p=>{{
 L.circleMarker([p[0],p[1]],{{radius:3+Math.min(Math.abs(p[4]),20)*0.4,color:'#fff',weight:1,fillColor:col(p[4]),fillOpacity:.9}})
 .bindTooltip(`本当 ${{p[2].toFixed(1)}} m／推定 ${{p[3].toFixed(1)}} m／偏り ${{p[4]>=0?'+':''}}${{p[4].toFixed(1)}} m<br>${{p[5]}}・下に柔らかい層 ${{p[6]?'あり':'なし'}}`).addTo(m)}});
</script></body></html>"""
    OUT.write_text(page, encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
