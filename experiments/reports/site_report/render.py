"""report.json（make_report.py）から、1 枚レポートの HTML を組む。使い方: uv run python experiments/reports/site_report/render.py"""
import html, json, sys
from pathlib import Path
H = Path(__file__).resolve().parent; ROOT = H.parents[2]; OUT = ROOT / "data/artifacts/site_report"
sys.path.insert(0, str(ROOT / "experiments/E52_liquefaction")); sys.path.insert(0, str(H))
from soil import soil_class  # noqa: E402
from make_report import SOIL, PLACE  # noqa: E402
J = json.loads((OUT / "report.json").read_text(encoding="utf-8")); E = lambda s: html.escape(str(s))  # noqa: E731
N = J["near"]; pred, lo, hi, z = J["pred"], J["lo"], J["hi"], J["z"]; U = J["ub"]; pc = lambda v: f"{v * 100:.0f}%"  # noqa: E731
LET = "ABCDE"; ZM = 30; Y = lambda d: 74 + d * 13  # noqa: E731


def section():
    W = 1000; o = []
    for d in range(0, ZM + 1, 5):
        o.append(f'<line x1="44" x2="{W}" y1="{Y(d)}" y2="{Y(d)}" class="g"/><text x="36" y="{Y(d) + 5}" text-anchor="end">{d}</text>')
    o.append('<text x="36" y="52" text-anchor="end">m</text>')
    o.append(f'<rect x="60" y="{Y(lo)}" width="150" height="{Y(hi) - Y(lo)}" class="band"/><line x1="60" x2="210" y1="{Y(pred)}" y2="{Y(pred)}" class="est"/>'
             f'<text x="135" y="28" text-anchor="middle" class="h">この地点</text><text x="135" y="50" text-anchor="middle">推定</text>'
             f'<text x="135" y="{Y(pred) - 9}" text-anchor="middle" class="big">{pred:.0f} m</text><text x="135" y="{Y(lo) + 20}" text-anchor="middle">浅い側 {lo:.0f} m</text><text x="135" y="{Y(hi) - 9}" text-anchor="middle">深い側 {hi:.0f} m</text>')
    for i, q in enumerate(N):
        x = 262 + i * 150
        o.append(f'<text x="{x + 45}" y="28" text-anchor="middle" class="h">{LET[i]}</text><text x="{x + 45}" y="50" text-anchor="middle">{q["d"]:.0f} m 先</text>')
        for a, b, n in q["layers"]:
            b = min(b, ZM); c = SOIL[soil_class(n)]
            o.append(f'<rect x="{x}" y="{Y(a):.1f}" width="34" height="{(b - a) * 13:.1f}" fill="{c[1]}" class="ly"><title>{E(n)} {a}〜{b} m</title></rect>')
        for d, v in q["spt"]:
            if d <= ZM: o.append(f'<rect x="{x + 38}" y="{Y(d) - 3:.1f}" width="{min(v, 50) * 1.0:.1f}" height="6" class="{"n5" if v >= 50 else "n"}"/>')
        if q["gw"] is not None: o.append(f'<path d="M{x - 13} {Y(q["gw"]) - 9:.1f}h12l-6 9z" class="w"/>')
        if q["sup"]: o.append(f'<line x1="{x - 4}" x2="{x + 92}" y1="{Y(q["sup"]):.1f}" y2="{Y(q["sup"]):.1f}" class="est"/><text x="{x + 45}" y="{Y(min(q["total_depth_m"], ZM)) + 24:.1f}" text-anchor="middle" class="h">{q["sup"]:.1f} m</text>')
    return f'<svg viewBox="0 0 {W} {Y(ZM) + 14}" role="img" aria-label="この地点の推定と、近くの柱状図 5 本">{"".join(o)}</svg>'


def mapsvg():
    r = 500 / J["mpp"]; p = J["pts"]; o = [f'<circle cx="{p[0][0]}" cy="{p[0][1]}" r="{r:.0f}" class="ring"/><text x="{p[0][0] + 8}" y="{p[0][1] - r - 8:.0f}" class="ml">半径 500 m</text>']
    # 近い点どうしの文字が重ならないように、下から順に位置をずらす
    lab = []
    for i, (x, y) in enumerate(p[1:]):
        ly = y
        while any(abs(ly - b) < 28 and abs(x - a) < 60 for a, b in lab): ly += 4
        lab.append((x, ly))
        o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="7" class="pt"/><text x="{x - 14:.0f}" y="{ly + 8:.0f}" text-anchor="end" class="ml">{LET[i]}</text>')
    o.append(f'<circle cx="{p[0][0]}" cy="{p[0][1]}" r="11" class="me"/><text x="{p[0][0] + 18}" y="{p[0][1] + 8}" class="ml">この地点</text>')
    return f'<svg viewBox="0 0 760 520" role="img" aria-label="地点と近くの柱状図の位置"><image href="data:image/png;base64,{(OUT / "map.b64").read_text()}" width="760" height="520"/>{"".join(o)}</svg>'


sup = [q["sup"] for q in N if q["sup"]]; used = {soil_class(n) for q in N for a, b, n in q["layers"] if a < ZM}
key = "".join(f'<span><i style="background:{v[1]}"></i>{v[0]}</span>' for k, v in SOIL.items() if k in used)
rows = "".join(f'<tr><td><b>{LET[i]}</b></td><td>{q["d"]:.0f} m</td><td>{q["sup"]:.1f} m</td><td>{"—" if q["gw"] is None else format(q["gw"], ".1f") + " m"}</td><td>{"—" if q["sand"] is None else format(q["sand"], ".1f") + " m"}</td>'
               f'<td>{E(q["name"].replace("　", " ").replace("№１", "No.1"))[:46]} {("<a href=" + chr(34) + E(q["source_url"]) + chr(34) + ">柱状図 PDF</a>") if q["source_url"] else ""}</td></tr>' for i, q in enumerate(N))
hz = "".join(f'<tr><td>{E(a)}</td><td>{"<b>" + E(b) + "</b>" if not b.startswith("想定") else E(b)}</td></tr>' for a, b in J["hazard"])
CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#17120f);--ink:light-dark(#241a15,#f3ece6);--sub:light-dark(#66574d,#bdaea3);--ln:light-dark(#dcd3cb,#43372f);--top:light-dark(#4a3024,#2b1c15);--a:light-dark(#cf3a22,#ff7a5e);--f:light-dark(#f6e3dc,#3a2019);--w:light-dark(#1f6f9f,#7cc0e6)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 "Zen Kaku Gothic New","Noto Sans JP",sans-serif;overflow-x:clip}
.b{padding:clamp(22px,3vw,40px) max(5vw,16px)}.b>*{max-width:1160px;margin-inline:auto}
header{background:var(--top);color:#fff}h1{font-size:clamp(28px,4.2vw,46px);line-height:1.2;margin:6px auto 14px;font-weight:700;text-wrap:balance;word-break:auto-phrase}
h2{font-size:23px;line-height:1.35;margin:0 0 8px;word-break:auto-phrase}p{margin:0 0 12px;max-width:44em}header p{margin-inline:auto;max-width:1160px}
.scroll{overflow-x:auto}.fig svg{display:block;width:100%;min-width:760px}svg text{font-size:15px;fill:var(--sub)}svg .h{font-weight:700;fill:var(--ink);font-size:17px}svg .big{font-size:26px;font-weight:700;fill:var(--a)}
.g{stroke:var(--ln)}.band{fill:var(--f)}.est{stroke:var(--a);stroke-width:4}.ly{stroke:var(--bg);stroke-width:1}.n{fill:var(--sub);opacity:.55}.n5{fill:var(--ink)}.w{fill:var(--w)}
.key{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:14px;color:var(--sub);margin-top:8px}.key i{display:inline-block;width:14px;height:14px;margin-right:6px;vertical-align:-2px}
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px 44px}.dig{background:var(--f)}.num{font-size:clamp(34px,5vw,54px);font-weight:700;line-height:1.1;color:var(--a);margin:0 0 6px}
table{border-collapse:collapse;width:100%;font-size:15px}th,td{text-align:left;padding:8px 10px 8px 0;border-bottom:1px solid var(--ln);vertical-align:top}th{color:var(--sub);font-weight:500}td:not(:last-child){white-space:nowrap}
a{color:var(--a)}.map svg{display:block;width:100%;height:auto}.ring{fill:none;stroke:#cf3a22;stroke-width:2;stroke-dasharray:6 6}.pt{fill:#241a15;stroke:#fff;stroke-width:2}.me{fill:#cf3a22;stroke:#fff;stroke-width:3}svg .ml{font-size:22px;font-weight:700;fill:#241a15;stroke:#fff;stroke-width:5;paint-order:stroke}
.ans{background:var(--top);color:#fff}.s{font-size:14px;color:var(--sub)}.s p{max-width:none}
@media(max-width:760px){.two{grid-template-columns:minmax(0,1fr)}.stack thead{display:none}.stack tr{display:grid;padding-block:10px;border-bottom:1px solid var(--ln)}.stack td,.stack td:not(:last-child){display:flow-root;border:0;padding:3px 0 3px 9em;white-space:normal}.stack td::before{content:attr(data-l);float:left;width:8.5em;margin-left:-9em;color:var(--sub)}td:not(:last-child){white-space:normal}}
@media print{@page{size:A4;margin:8mm}body{font-size:11px}.b{padding:8px 0}.b:is(header,.ans){padding:10px 12px}h1{font-size:22px}h2{font-size:14px}.fig svg{min-width:0}table{font-size:10px}td,th{padding:3px 6px 3px 0}.num{font-size:24px}header,.ans,.dig,svg{-webkit-print-color-adjust:exact;print-color-adjust:exact}.two{gap:10px 20px}.map svg{max-height:62mm}.s{font-size:8.5px}}
"""
T = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>調査前の地盤レポート</title>
<meta name="claude:search" content="ボーリング調査の前に見る、1 地点の地盤レポートの見本。支持層の深度の推定と幅、近くの柱状図 5 本の並び、掘る深さの目安、浸水などのハザードを 1 枚にまとめたページ。茶色の帯と、地層の色を使った断面の図がある。">
<meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap"><style>{CSS}</style></head><body>
<header class="b"><p>調査前の地盤レポート（見本）　{E(PLACE)}</p><h1>支持層は深さ {pred:.0f} m 前後の見込み。{lo:.0f}〜{hi:.0f} m の幅で備える</h1>
<p>近くの柱状図 5 本では、{min(sup):.1f}〜{max(sup):.1f} m で支持層に届いている。</p></header>
<section class="b fig"><div class="scroll">{section()}</div><div class="key">{key}<span><i style="background:var(--a);height:4px;vertical-align:4px"></i>支持層の上面</span><span><i style="background:var(--ink);height:7px;vertical-align:2px"></i>N 値 50 以上（横棒の長さが N 値）</span><span><i style="background:var(--w);clip-path:polygon(0 0,100% 0,50% 100%)"></i>地下水位</span></div>
<p class="s" style="margin-top:8px">縦軸は地表からの深さ。支持層は、N 値 50 以上が始まり、その下 3 m も 50 以上が続く最初の深さ。帯は 80% の幅。</p></section>
<section class="b dig"><div class="two"><div><h2>掘る深さの目安</h2><p class="num">{pred + 3:.0f} m、延びれば {hi + 3:.0f} m</p><p>支持層を 3 m 確かめる長さを足した値。{pred + 3:.0f} m で見積もり、{hi + 3:.0f} m までの延長を契約に入れておく想定。</p></div>
<div><h2>この目安で足りた割合</h2><p>学習に使っていない 138 地点で数えると、推定の深さ＋3 m で足りたのは {pc(U["全体"]["推定の深さ + 3 m で足りた"])}、深い側＋3 m で足りたのは {pc(U["全体"]["上限 + 3 m で足りた"])}。</p><p>支持層が 15〜30 m にある地点では、深い側＋3 m でも {pc(U["15〜30 m"]["上限 + 3 m で足りた"])} にとどまる。近くの柱状図が推定より深いときは、長めに見ておく。</p></div></div></section>
<section class="b"><div class="two"><div class="map">{mapsvg()}</div><div><h2>水害と土砂災害</h2><table><tbody>{hz}</tbody></table><p class="s" style="margin-top:10px">地形の分類：自然の地形は{E(J["landform"][0])}、人の手が入った地形は{E(J["landform"][1])}。</p></div></div></section>
<section class="b"><h2>近くの柱状図</h2><table class="stack"><thead><tr><th>記号</th><th>距離</th><th>支持層</th><th>地下水位</th><th>水位より下の砂・礫</th><th>調査</th></tr></thead><tbody>{rows}</tbody></table>
<p class="s" style="margin-top:10px">同じ工事からは 1 本だけを選び、近い順に 5 本。調査の名前は元のデータのまま。</p><p style="margin-top:4px">液状化：水位より下の砂・礫の厚さ（深さ 20 m まで）を示すだけで、危険度の判定はしていない。2005 年の福岡県西方沖地震で噴砂が確かめられた沿岸の地点のうち、一番近いものは約 {J["boil_m"] / 1000:.1f} km 先。</p></section>
<section class="b ans"><h2>実際に掘った結果（見本なので付けた答え合わせ）</h2><p>この地点の支持層は {z:.1f} m だった。推定は {abs(pred - z):.1f} m 深く、80% の幅には入っていた。必要な掘る長さは {z + 3:.0f} m で、{pred + 3:.0f} m の見積もりで足りた。推定は、この地点と同じ工事の柱状図を使わずに計算した。</p></section>
<footer class="b s"><p>見本の地点は、テスト用に取り分けた市の建物の工事 18 地点のうち、集合住宅で、誤差が全体の中央値（3.0 m）に最も近いもの。テスト 138 地点の誤差の平均は 3.9 m、80% の幅に入った割合は 80%。</p>
<p>参考の値で、地盤調査の代わりにはならない。ハザードは地点 1 点の値で、市が出すハザードマップを必ず確かめる。不動産の重要事項説明には使えない。</p>
<p>出典：福岡市 地質調査（ボーリング）調査データ（CC BY）、国土地盤情報検索サイト（KuniJiban）の地盤情報、国土地理院 地理院タイル（淡色地図・標高・地形分類）、産総研 海陸シームレス地質情報集「福岡沿岸域」（2013）、ハザードマップポータルサイトのオープンデータ（{E(J["date"])} に利用）、地盤工学会 福岡県西方沖地震の調査報告（2005）。いずれも加工して作成。</p></footer>
<script>for(const t of document.querySelectorAll('.stack')){{const h=[...t.rows[0].cells].map(c=>c.textContent);for(const r of t.tBodies[0].rows)[...r.cells].forEach((c,i)=>c.dataset.l=h[i])}}</script></body></html>"""
(OUT / "index.html").write_text(T, encoding="utf-8"); print(len(T))
