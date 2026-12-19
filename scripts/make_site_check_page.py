"""実験 0 の結果（学習用の表の数）と、確かめてほしい地点の一覧を 1 枚の HTML にする。

使い方: python3 scripts/make_site_check_page.py   （先に scripts/build_dataset.py）
出力:   data/artifacts/site_check/index.html

図の主張: ほとんどの地点で柱状図の孔口標高は国土地理院の標高と 2 m 以内で合い、5 m 以上ずれる地点は一部である。
図が数えるもの: 学習に使う地点のうち、標高が仮の基準で書かれた地点を除いた地点の数（1 本 = 1 地点）。
  横軸は |孔口標高 − 国土地理院の標高（DEM）|（m）の区間。
一覧: 差が 5 m 以上の地点（flag_elev=1）を差の絶対値の大きい順に並べる。判定はブラウザに保存し、TSV で書き出す。
"""
import csv
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "derived"
BINS = [(0, 0.5, "0.5 m 未満"), (0.5, 1, "0.5〜1 m"), (1, 2, "1〜2 m"), (2, 5, "2〜5 m"), (5, 20, "5〜20 m"), (20, 1e9, "20 m 以上")]


def chart(counts):
    W, bh, gap, lab = 680, 24, 14, 110
    mx = max(c for _, c in counts)
    H = len(counts) * (bh + gap) + 10
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="孔口標高と国土地理院の標高の差ごとの地点数">']
    for i, (name, c) in enumerate(counts):
        y = i * (bh + gap) + 4
        w = max(2, (W - lab - 80) * c / mx)
        cls = "q" if i >= 4 else "k"
        s.append(f'<text class="lb" x="{lab - 10}" y="{y + bh * 0.7:.1f}">{name}</text>'
                 f'<rect class="{cls}" x="{lab}" y="{y}" width="{w:.1f}" height="{bh}"/>'
                 f'<text class="val" x="{lab + w + 8:.1f}" y="{y + bh * 0.7:.1f}">{c} 地点</text>')
    s.append(f'<line class="ax" x1="{lab}" y1="0" x2="{lab}" y2="{H - 6}"/></svg>')
    return "".join(s)


def main():
    rows = list(csv.DictReader((D / "sites.csv").open(encoding="utf-8")))
    summ = json.loads((D / "dataset_summary.json").read_text(encoding="utf-8"))
    rel = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))[-1]
    url = {"city_" + b["id"]: b["source_url"] for b in json.loads(rel.read_text(encoding="utf-8"))}
    use = [r for r in rows if r["use"] == "1" and r["elev_local_bm"] == "0" and r["elev_m"] and r["dem_m"]]
    diffs = [abs(float(r["elev_m"]) - float(r["dem_m"])) for r in use]
    counts = [(n, sum(lo <= x < hi for x in diffs)) for lo, hi, n in BINS]
    within2 = sum(x < 2 for x in diffs)
    flag = sorted([r for r in rows if r["use"] == "1" and r["flag_elev"] == "1"],
                  key=lambda r: -abs(float(r["elev_m"]) - float(r["dem_m"])))
    pq = {"written": "柱状図の緯度経度", "address": "住所検索（町丁目の代表点）", "written_tokyo_converted": "柱状図の緯度経度（日本測地系から直した）"}
    tr = []
    for r in flag:
        lat, lon = float(r["lat"]), float(r["lon"])
        d = float(r["elev_m"]) - float(r["dem_m"])
        src = f'<a href="{url[r["site"]]}" target="_blank" rel="noopener">PDF</a>' if r["site"] in url else "KuniJiban"
        tr.append(f'<tr data-id="{r["site"]}"><td>{html.escape(r["name"])}<br><small>{r["site"]}</small></td>'
                  f'<td class="n">{float(r["elev_m"]):.2f}</td><td class="n">{float(r["dem_m"]):.1f}</td><td class="n">{d:+.1f}</td>'
                  f'<td>{pq.get(r["pos_quality"], r["pos_quality"])}</td>'
                  f'<td><a href="https://maps.gsi.go.jp/#17/{lat:.6f}/{lon:.6f}/" target="_blank" rel="noopener">地図</a> ・ {src}</td>'
                  '<td><select><option value="">－</option><option>位置が違う</option><option>標高が違う</option>'
                  '<option>どちらも正しい（土地が変わった）</option><option>分からない</option></select></td></tr>')
    tpl = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"):tpl.index("</style>")] + (
        ".lb{font:14px Inter,'Noto Sans JP',sans-serif;fill:var(--ink);text-anchor:end}"
        ".val{font:600 14px Inter,sans-serif;fill:var(--ink)}.ax{stroke:var(--ink)}"
        ".k{fill:var(--slate)}.q{fill:var(--red)}td.n{text-align:right;font-variant-numeric:tabular-nums}"
        "main a{color:var(--slate)}select{font:inherit;padding:2px;max-width:10em}table{min-width:900px}button{font:inherit;padding:6px 14px;margin:8px 8px 8px 0}"
        "tr.done{background:#f3f6f1}</style>")
    reasons = "".join(f"<li>{html.escape(k)}：{v} 地点</li>" for k, v in summ["外した理由ごとの数"].items() if k != "使う")
    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>実験 0：学習用の表と、確かめてほしい地点</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&family=Noto+Sans+JP:wght@400;600&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
{style}
</head>
<body>
<header class="band">
<span class="tab">実験 0</span>
<h1>学習用の表と、確かめてほしい地点</h1>
<div class="top">
<figure>
{chart(counts)}
<figcaption>柱状図の孔口標高と国土地理院の標高（DEM）の差の大きさごとの地点数（{len(diffs)} 地点。標高が仮の基準で書かれた地点を除く）。赤は差が 5 m 以上で、下の一覧で確かめてほしい地点。</figcaption>
</figure>
<div class="fig">
<div><b class="r">{summ["学習に使う地点"]} 地点</b><span>学習に使う地点（福岡市 {summ["うち福岡市"]}、KuniJiban {summ["うち KuniJiban"]}）。全 {summ["地点（福岡市＋KuniJiban）"]} 地点から外したものを除いた数</span></div>
<div><b>{summ["支持層に届いた地点"]} 地点</b><span>支持層（N 値 50 以上）に届いた地点。届かなかった {summ["届かなかった地点"]} 地点は「掘った深さより深い」として扱う</span></div>
<div><b>{within2 / len(diffs) * 100:.1f}%</b><span>孔口標高と DEM の差が 2 m 未満の地点の割合</span></div>
</div>
</div>
</header>
<main class="band">
<h2>やったこと</h2>
<ul>
<li>KuniJiban の XML 580 件を読み、福岡市の柱状図と同じ形（1 地点 1 行、標準貫入試験、土質の層）にした。</li>
<li><b>測地系</b>：福岡市の柱状図の緯度経度は書かれたままを使う。調査はすべて 2003 年以降で、住所の町名とも書かれたままの位置のほうが合った。KuniJiban で測地系が「日本測地系」と書かれた {summ["日本測地系から直した点"]} 地点（学習に使う数）は、今の測地系に直した。直したほうが DEM の標高と合う点が多かった。</li>
<li><b>標高</b>：地下鉄の調査など、標高に 100 m を足した基準で書かれた {summ["+100 m 基準を直した点"]} 地点は 100 m を引いた。仮の基準で書かれた {summ["仮の基準で標高が書かれた点"]} 地点は、標高を入力に使わない。</li>
<li><b>外した地点</b>：<ul>{reasons}</ul>同じ調査の重なりは、20 m 未満の距離で掘った深さが 0.5 m 以内の組である（福岡市どうし、KuniJiban どうしで見つかった。福岡市と KuniJiban の間の重なりは無かった）。</li>
</ul>
<h2>確かめてほしい地点（{len(flag)} 地点）</h2>
<p>孔口標高と国土地理院の標高の差が 5 m 以上の地点を、差の大きい順に並べた。「地図」で地理院地図の位置を開き、柱状図（PDF）の調査名・住所と合うかを見て、右の欄を選ぶ。選んだ内容はこのブラウザに残る。終わったら「TSV をコピー」を押して、会話に貼る。確かめる前の実験 1 は、これらの地点を入れた場合と外した場合の両方で回す。</p>
<button id="cp">TSV をコピー</button><span id="st"></span>
<div class="scroll"><table>
<thead><tr><th>調査名</th><th>孔口標高 (m)</th><th>DEM (m)</th><th>差 (m)</th><th>位置の元</th><th>見る</th><th>判定</th></tr></thead>
<tbody>{"".join(tr)}</tbody></table></div>
</main>
<script>
const KEY='site_check_v1';let S={{}};try{{S=JSON.parse(localStorage.getItem(KEY)||'{{}}')}}catch(e){{}}
const save=()=>{{try{{localStorage.setItem(KEY,JSON.stringify(S))}}catch(e){{}}}};
document.querySelectorAll('tbody tr').forEach(tr=>{{const id=tr.dataset.id,sel=tr.querySelector('select');
 if(S[id]){{sel.value=S[id];tr.classList.add('done')}}
 sel.addEventListener('change',()=>{{S[id]=sel.value;tr.classList.toggle('done',!!sel.value);save()}})}});
document.getElementById('cp').onclick=()=>{{const t=Object.entries(S).filter(([k,v])=>v).map(([k,v])=>k+'\\t'+v).join('\\n');
 navigator.clipboard.writeText(t).then(()=>{{document.getElementById('st').textContent=' '+Object.values(S).filter(v=>v).length+' 件をコピーした'}},
 ()=>{{prompt('コピーしてください',t)}})}};
</script>
</body>
</html>
"""
    out = ROOT / "data" / "artifacts" / "site_check"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(out / "index.html", len(page) // 1024, "KB", counts, f"within2={within2}/{len(diffs)}")


if __name__ == "__main__":
    main()
