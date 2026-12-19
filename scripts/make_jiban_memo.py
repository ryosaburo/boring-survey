"""住所 1 か所の「地盤メモ」（見本）を HTML と PDF で作る。

使い方: uv run python scripts/make_jiban_memo.py --lat 33.5902 --lon 130.4017 --label "福岡市中央区天神1-8-1（福岡市役所）付近" --out docs/memo/shiyakusho
入力: data/derived/sites.csv（孔の位置と N 値 50 の深さ）、map_grid.csv（250 m 格子の推定）、
      claude_extract*/（市の柱状図の読み取り）、kuni_layers.csv・kuni_spt.csv（KuniJiban）、city_points.csv（元の PDF の URL）
数字の定義: 支持層の深さ = 標準貫入試験の N 値が初めて 50 以上になる深さ（sites.csv の n50_depth_m）。
"""
import argparse, csv, json, math, os, html, subprocess, datetime

D = "data/derived"
ap = argparse.ArgumentParser()
ap.add_argument("--lat", type=float, required=True)
ap.add_argument("--lon", type=float, required=True)
ap.add_argument("--label", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--radius_m", type=float, default=1000)
ap.add_argument("--n_chart", type=int, default=3)
a = ap.parse_args()
e = html.escape


def dist_m(lat, lon):
    return 1000 * math.hypot((lat - a.lat) * 111.0, (lon - a.lon) * 111.0 * math.cos(math.radians(a.lat)))


# 近くの孔
sites = [r for r in csv.DictReader(open(f"{D}/sites.csv")) if r["lat"]]
for r in sites:
    r["d"] = dist_m(float(r["lat"]), float(r["lon"]))
near = sorted([r for r in sites if r["d"] <= a.radius_m], key=lambda r: r["d"])

urls = {}
for r in csv.DictReader(open(f"{D}/city_points.csv")):
    urls[r["filename"][:8]] = r["url"]


def city_json(sid):
    k = sid.split("_")[1]
    for sub in ("claude_extract_opus2", "claude_extract"):
        p = f"{D}/{sub}/{k}.json"
        if os.path.exists(p):
            return json.load(open(p))
    return None


kl, ks = {}, {}
for r in csv.DictReader(open(f"{D}/kuni_layers.csv")):
    kl.setdefault(r["site"], []).append((float(r["bottom_m"]), r["soil"]))
for r in csv.DictReader(open(f"{D}/kuni_spt.csv")):
    try:
        n = float(r["blows"]) * 300 / float(r["penetration_cm"])  # 打撃回数を 30 cm あたりに直す（penetration は mm）
    except (ValueError, ZeroDivisionError):
        continue
    ks.setdefault(r["site"], []).append((float(r["depth_m"]), min(n, 60)))


def profile(r):
    """(層 [(上端, 下端, 土質)], N 値 [(深さ, N)])"""
    if r["src"] == "city":
        j = city_json(r["site"])
        if not j:
            return [], []
        lay = [(l["top_m"], l["bottom_m"], l["soil"] or "") for l in j["layers"] if l.get("bottom_m") is not None]
        spt = [(s["depth_m"], min(s["n_value"], 60)) for s in j["spt"] if s.get("n_value") is not None and s.get("depth_m") is not None]
        return lay, spt
    L = sorted(kl.get(r["site"], []))
    lay, top = [], 0.0
    for b, s in L:
        lay.append((top, b, s)); top = b
    return lay, sorted(ks.get(r["site"], []))


# 格子の推定
G = list(csv.DictReader(open(f"{D}/map_grid.csv")))
g = min(G, key=lambda r: dist_m(float(r["lat"]), float(r["lon"])))
gd = dist_m(float(g["lat"]), float(g["lon"]))
pred, lo, hi = float(g["pred"]), float(g["lo"]), float(g["hi"])


def depth_txt(r):
    if r["n50_reached"] == "1":
        return f"{float(r['n50_depth_m']):.1f} m"
    return f"{float(r['total_depth_m']):.1f} m まで届かず"


def src_link(r):
    if r["src"] == "city":
        u = urls.get(r["site"].split("_")[1])
        return f'<a href="{e(u)}">福岡市の柱状図（PDF）</a>' if u else "福岡市の柱状図"
    return f"国土地盤情報（KuniJiban） ID {e(r['site'].split('_')[1])}"


rows = "".join(
    f"<tr><td class=n>{r['d']:.0f} m</td><td>{e(r['survey_year'] or '—')}</td><td class=n>{float(r['total_depth_m']):.1f} m</td>"
    f"<td class=n><b>{depth_txt(r)}</b></td><td>{e(r['name'])}</td><td>{src_link(r)}</td></tr>"
    for r in near[:10]
)


# N 値のグラフ（近い順に、N 値のある孔を n_chart 本）
def chart(r, lay, spt, maxd):
    W, H, L = 230, 330, 96
    y = lambda z: 22 + (H - 40) * z / maxd
    x = lambda n: L + (W - L - 10) * n / 60
    s = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="N値と地層">']
    s.append(f'<text x="{L}" y="12" class=t>{r["d"]:.0f} m 先</text>')
    for z in range(0, int(maxd) + 1, 10):
        s.append(f'<line x1="{L}" x2="{W-10}" y1="{y(z):.1f}" y2="{y(z):.1f}" class=g /><text x="{L-4}" y="{y(z)+4:.1f}" class=a text-anchor=end>{z}m</text>')
    for n in (0, 30, 50):
        s.append(f'<line x1="{x(n):.1f}" x2="{x(n):.1f}" y1="22" y2="{H-18}" class="{"r" if n==50 else "g"}" /><text x="{x(n):.1f}" y="{H-4}" class=a text-anchor=middle>{n}</text>')
    for t, b, soil in lay:
        if b - t >= maxd / 22:
            s.append(f'<text x="2" y="{y((t+b)/2)+4:.1f}" class=s>{e(soil[:7])}</text>')
        s.append(f'<line x1="0" x2="{L-30}" y1="{y(b):.1f}" y2="{y(b):.1f}" class=g />')
    pts = " ".join(f"{x(n):.1f},{y(z):.1f}" for z, n in spt)
    s.append(f'<polyline points="{pts}" class=p />')
    s += [f'<circle cx="{x(n):.1f}" cy="{y(z):.1f}" r="2.4" class=c />' for z, n in spt]
    if r["n50_reached"] == "1":
        z = float(r["n50_depth_m"]); s.append(f'<line x1="{L}" x2="{W-10}" y1="{y(z):.1f}" y2="{y(z):.1f}" class=b /><text x="{W-10}" y="{y(z)-3:.1f}" class=bt text-anchor=end>N≧50 {z:.1f}m</text>')
    s.append("</svg>")
    return "".join(s)


charts, used = [], []
for r in near:
    lay, spt = profile(r)
    if len(spt) >= 3:
        used.append((r, lay, spt))
    if len(used) == a.n_chart:
        break
maxd = max([max(z for z, _ in spt) for _, _, spt in used] + [hi, 20])
maxd = 10 * math.ceil(maxd / 10)
charts = "".join(f'<figure>{chart(r, lay, spt, maxd)}<figcaption>{e(r["name"][:34])}</figcaption></figure>' for r, lay, spt in used)

n500 = sum(r["d"] <= 500 for r in near)
reached = [float(r["n50_depth_m"]) for r in near[:5] if r["n50_reached"] == "1"]
today = datetime.date.today().strftime("%Y-%m-%d")

page = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>地盤メモ（見本）</title>
<meta name="claude:search" content="住所1か所の地盤メモの見本。近くのボーリング柱状図の一覧とN値のグラフ、支持層の深さの推定とその幅、出典と免責を1枚にまとめた報告書。地盤レポート、地盤カルテとも呼ばれる。">
<style>
:root{{color-scheme:light}}*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:#fff;color:#111;font:14px/1.6 "Noto Sans JP",system-ui,sans-serif}}
main{{max-width:820px;margin:0 auto;padding:24px 18px}}
h1{{font-size:26px;margin:0 0 2px;line-height:1.2}}h2{{font-size:16px;margin:20px 0 6px;border-top:2px solid #111;padding-top:6px}}
.sub{{color:#555;font-size:13px}}
.key{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0;border:2px solid #111;margin-top:14px}}
.key div{{padding:10px 12px;border-right:1px solid #ddd}}.key b{{display:block;font-size:30px;line-height:1.1}}.key .hot b{{color:#e4002b}}.key span{{font-size:12px;color:#555}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:12.5px}}th,td{{text-align:left;padding:5px 6px;border-bottom:1px solid #ddd;vertical-align:top}}th{{border-bottom:2px solid #111}}td.n{{white-space:nowrap;text-align:right}}
.charts{{display:flex;flex-wrap:wrap;gap:8px}}figure{{margin:0}}figcaption{{font-size:11px;color:#555;max-width:230px}}
svg text{{font-size:10px;fill:#333}}svg .t{{font-weight:700;fill:#111;font-size:11px}}svg .a{{fill:#777}}svg .s{{fill:#333}}
svg .g{{stroke:#e3e3e3}}svg .r{{stroke:#e4002b;stroke-dasharray:3 3}}svg .p{{fill:none;stroke:#111;stroke-width:1.5}}svg .c{{fill:#111}}svg .b{{stroke:#e4002b;stroke-width:1.5}}svg .bt{{fill:#e4002b;font-weight:700}}
.note{{font-size:12px;color:#444}}a{{color:#111}}
@media print{{main{{padding:0}}h2{{break-after:avoid}}figure,tr{{break-inside:avoid}}}}
</style></head><body><main>
<p class=sub>地盤メモ（見本）・作成 {today}</p>
<h1>{e(a.label)}</h1>
<p class=sub>緯度 {a.lat:.4f}・経度 {a.lon:.4f}／{e(g['ward'])}／地形：{e(g['landform'])}／標高 約 {float(g['elev']):.1f} m（地理院の 5 m 標高）</p>
<div class=key>
 <div class=hot><span>支持層（N 値 50 以上）の深さの推定</span><b>約 {pred:.0f} m</b><span>80% の確率で {lo:.0f}〜{hi:.0f} m の間</span></div>
 <div><span>500 m 以内のボーリング</span><b>{n500} 本</b><span>1 km 以内では {len(near)} 本</span></div>
 <div><span>近い 5 本で N 値 50 に届いた深さ</span><b>{(f"{min(reached):.0f}〜{max(reached):.0f} m" if reached else "—")}</b><span>{len(reached)} 本が届いた（残りは掘った深さまで届かず）</span></div>
</div>

<h2>近くのボーリング（近い順）</h2>
<div class=scroll><table><thead><tr><th>距離</th><th>調査年</th><th>掘った深さ</th><th>N 値 50 の深さ</th><th>調査名</th><th>出典</th></tr></thead><tbody>{rows}</tbody></table></div>

<h2>N 値と地層（近い {len(used)} 本）</h2>
<p class=note>黒い線が標準貫入試験の N 値（60 で打ち切り）、赤い点線が N 値 50、赤い実線が N 値が初めて 50 以上になった深さ。左は地層の名前。</p>
<div class=charts>{charts}</div>

<h2>推定の読み方</h2>
<p class=note>推定は、福岡市と国のボーリング、地形、産総研の地層の深さから学習したモデルの値で、250 m の格子の点（ここから {gd:.0f} m）の値です。場所と工事で分けた答え合わせでは、誤差の平均は約 4.5 m でした。20 m より深い所では誤差が大きく（平均 8 m）、浅めに出やすい傾向があります。この地点は推定が深いので、幅を広めに見てください。</p>

<h2>出典と注意</h2>
<p class=note>出典：福岡市「地質調査（ボーリング）調査データ」（CC BY）、国土地盤情報検索サイト（KuniJiban）の地盤情報、国土地理院の地形分類・5 m 標高、産業技術総合研究所「海陸シームレス地質情報集 福岡沿岸域」。<br>
このメモは公開データから作った参考情報で、地盤調査の代わりにはなりません。ボーリングは調査した時点の記録で、地点から離れるほど地層は変わりえます。建物の設計・基礎の判断には、その土地での地盤調査を行ってください。</p>
</main></body></html>"""
os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
open(a.out + ".html", "w").write(page)
subprocess.run(["google-chrome", "--headless=new", "--no-sandbox" if False else "--disable-gpu", f"--print-to-pdf={os.path.abspath(a.out)}.pdf",
                "--no-pdf-header-footer", "file://" + os.path.abspath(a.out + ".html")], check=False, capture_output=True, timeout=60)
print(a.out + ".html", os.path.exists(a.out + ".pdf"), f"pred={pred} lo={lo} hi={hi} near={len(near)} n500={n500} charts={len(used)}")
