"""E33 の確かめのページ（表と、目で見た地図）。出力: experiments/E33_flag_check/page/index.html と page/m*.jpg。"""
import csv
import html
import json
from pathlib import Path

from PIL import Image

H = Path(__file__).resolve().parent
OUT = H / "page"
SHOW = [("06", "今津の 4 孔（分からない）：5 m 標高より 14〜15 m 高い。近くに比べる孔が無い"),
        ("00_0", "拾六町 IC（地面が変わった）：外した孔（赤）は合っている孔（青）と同じ線の上で、5〜12 m 低い。調査のあとにインターチェンジの盛土"),
        ("04_0", "香椎駅東の国道 3 号（地面が変わった）：切土の所で +8〜+15 m、盛土の所で −6〜−9 m"),
        ("14", "那珂川橋（地面が変わった）：川の中の孔で、5 m 標高は都市高速の橋の上を拾っている"),
        ("01", "アイランドシティ（地面が変わった）：造成中の土地。同じ工事の隣の孔は +0.3 m で合っている"),
        ("39", "福岡城（分からない）：住所は城内だが、位置は約 500 m 南")]


def main():
    OUT.mkdir(exist_ok=True)
    S = json.loads((H / "results/verdict_summary.json").read_text(encoding="utf-8"))
    V = list(csv.DictReader((H / "results/verdict.csv").open(encoding="utf-8")))
    rows = "\n".join(f'<tr><td>{html.escape(v["分類"])}</td><td>{html.escape(v["project"][:36].replace("(", "（").replace(")", "）"))}</td><td class=n>{float(v["孔口標高"]):.2f}</td>'
                     f'<td class=n>{float(v["5m標高"]):.1f}</td><td class=n>{float(v["差"]):+.1f}</td><td>{html.escape(v["理由"])}</td></tr>'
                     for v in sorted(V, key=lambda v: (v["分類"], v["project"])))
    figs = []
    for no, cap in SHOW:
        Image.open(H / "maps" / f"{no}.png").convert("RGB").save(OUT / f"m{no}.jpg", quality=80)
        figs.append(f'<figure><img src="m{no}.jpg" alt="{html.escape(cap)}"><figcaption>{html.escape(cap)}</figcaption></figure>')
    cnt = "".join(f"<tr><td>{html.escape(k)}</td><td class=n>{n}</td></tr>" for k, n in S["分類"].items())
    page = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>標高のずれで外した 98 地点の確かめ</title><style>
body{{font-family:system-ui,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;color:#1d2433;line-height:1.7}} main{{max-width:1000px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:28px;line-height:1.35}} h2{{font-size:20px;margin-top:1.8em;border-top:1px solid #dde;padding-top:.8em}}
table{{border-collapse:collapse;width:100%;font-size:13px}} td,th{{padding:4px 6px;border-bottom:1px solid #e6e8ee;text-align:left;vertical-align:top}} .n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
figure{{margin:16px 0}} img{{width:100%;border:1px solid #dde}} figcaption{{font-size:13px;color:#445}} .claim{{background:#eef1f5;padding:10px 14px;border-radius:6px;font-size:14px}}
</style></head><body><main>
<p style="color:#556;font-size:14px">福岡市の支持層の深さの推定　学習の表の確かめ（2026-12-15）</p>
<h1>標高のずれで外した 98 地点のうち、7 地点は戻せる。74 地点は位置は合っていて、調査のあとに地面の高さが変わっていた</h1>
<p>柱状図の孔口標高と今の 5 m 標高が 5 m 以上違う福岡市内の 98 地点を、柱状図の文字起こしと PDF、住所の町名（地理院の逆ジオコーダ）、同じ工事・近くの別の工事の孔、地理院の地図と空中写真で確かめた。地図は {S["地図で目で確かめた工事"]} 工事ぶんを目で見た。</p>
<table style="width:auto"><tr><th>分類</th><th class=n>地点</th></tr>{cnt}</table>
<ul>
<li><b>位置を直す（2）</b>：柱状図に書かれた緯度が 10′ ずれていた（PDF の書き間違い）。直すと住所の町名が合い、標高の差は 0.19 m と 2.04 m になる。</li>
<li><b>標高が仮の基準（5）</b>：孔口標高が 0〜0.23 m で、現場で決めた基準（K.B.M など）からの高さ。支持層の深さは孔口からの深さなので、そのまま使える。</li>
<li><b>位置が住所の点（10）</b>：柱状図に緯度経度が無く、住所から位置を決めた地点。位置の誤差が数百 m ある。</li>
<li><b>地面が変わった（74）</b>：道路の盛土・切土・橋・造成地・斜面の孔。位置は工事の線や住所と合うが、今の地面は調査のときの孔口と 5〜30 m 違う。答え（孔口からの深さ）は今の地面からの深さと、その差だけずれる。</li>
<li><b>分からない（7）</b>：今津の 4 孔、中央ふ頭の 2 孔、福岡城の 1 孔。</li>
</ul>
<h2>目で見た地図の例</h2>
<div class=claim><b>この図の主張：</b>外した孔の多くは、同じ工事の合っている孔と同じ道路の線の上にあり、位置は正しい。<br>
<b>数えているもの：</b>1 点が 1 孔。赤は外した孔（数字は孔口標高 − 5 m 標高、m）、青は同じ工事の外していない孔。左が地理院の標準地図、右が空中写真。<br>
選び方：外した孔の多い工事の上位 3 つ（拾六町 IC・香椎駅東・アイランドシティ）と、分類ごとの例（那珂川橋・今津・福岡城）。</div>
{"".join(figs)}
<h2>98 地点の表</h2>
<table><tr><th>分類</th><th>工事</th><th class=n>孔口標高</th><th class=n>5 m 標高</th><th class=n>差</th><th>理由</th></tr>
{rows}</table>
<p style="color:#556;font-size:13px">作り方：experiments/E33_flag_check/check.py（照合）、render.py（地図）、verdict.py（分類）、make_page.py（このページ）。地図と写真は地理院タイル。</p>
</main></body></html>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(OUT / "index.html")


if __name__ == "__main__":
    main()
