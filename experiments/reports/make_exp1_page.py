"""実験 1 の結果（experiments/reports/exp1_results.md）を、距離の帯ごとの MAE の図と一緒に 1 枚の HTML にする。

使い方: uv run python experiments/reports/make_exp1_page.py
出力:   data/artifacts/exp1/index.html

図の主張: 近くの地点を使う方法は中央値より誤差が小さいが、1 km より遠い土地では差が縮む。
図が数えるもの: 場所で分けた交差検証での、支持層の深さの MAE（m）。答え合わせの地点（支持層に届いた地点）1 つにつき誤差 1 つ。
  棒 = 5 回の繰り返しの平均、ひげ = 5 回の標準偏差。帯は、答え合わせの地点から一番近い学習の地点までの距離。
"""
import json
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
METH = [("全体の中央値", "m0"), ("最寄りの地点", "m1"), ("距離の重み付き平均", "m2"), ("クリギング", "m3")]


def chart(res, bands):
    W, H, L, B, T = 700, 330, 46, 52, 30
    ymax = 8.0
    gw = (W - L - 10) / len(bands)
    bw = gw / (len(METH) + 1.2)
    Y = lambda v: T + (H - T - B) * (1 - v / ymax)
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="距離の帯ごとの支持層の深さの MAE">']
    for v in range(0, 9, 2):
        s.append(f'<line class="grid" x1="{L}" y1="{Y(v):.1f}" x2="{W - 10}" y2="{Y(v):.1f}"/><text class="ty" x="{L - 6}" y="{Y(v) + 4:.1f}">{v}</text>')
    s.append(f'<text class="ty" style="text-anchor:start" x="0" y="{T - 12}">MAE (m)</text>')
    for i, b in enumerate(bands):
        x0 = L + i * gw + bw * 0.6
        for j, (m, cls) in enumerate(METH):
            a = res[m][b]["MAE"]
            mu, sd = a["平均"], a["標準偏差"]
            x = x0 + j * bw
            s.append(f'<rect class="{cls}" x="{x:.1f}" y="{Y(mu):.1f}" width="{bw * 0.9:.1f}" height="{Y(0) - Y(mu):.1f}"/>'
                     f'<line class="err" x1="{x + bw * 0.45:.1f}" y1="{Y(mu + sd):.1f}" x2="{x + bw * 0.45:.1f}" y2="{Y(max(mu - sd, 0)):.1f}"/>')
        s.append(f'<text class="tx" x="{L + i * gw + gw / 2:.1f}" y="{H - B + 20}">{b}</text>')
    lx = L
    for m, cls in METH:
        s.append(f'<rect class="{cls}" x="{lx}" y="{H - 18}" width="12" height="12"/><text class="lg" x="{lx + 17}" y="{H - 8}">{m}</text>')
        lx += 30 + 15 * len(m)
    s.append("</svg>")
    return "".join(s)


def main():
    d = json.loads((ROOT / "data" / "derived" / "exp1_results.json").read_text(encoding="utf-8"))
    res = d["成績"]["spatial"]
    bands = [b for b in res["クリギング"] if b != "全体"]
    md = (ROOT / "experiments" / "reports" / "exp1_results.md").read_text(encoding="utf-8")
    body = markdown.markdown(md.split("\n", 2)[2], extensions=["tables"])
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    tpl = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"):tpl.index("</style>")] + (
        ".ty{font:12px Inter,sans-serif;fill:var(--mut);text-anchor:end}.tx{font:13px Inter,'Noto Sans JP',sans-serif;fill:var(--ink);text-anchor:middle}"
        ".lg{font:12px Inter,'Noto Sans JP',sans-serif;fill:var(--ink)}.grid{stroke:#e3e3e3}.err{stroke:var(--ink);stroke-width:1.5}"
        ".m0{fill:#b9bec4}.m1{fill:#8aa3b8}.m2{fill:var(--slate)}.m3{fill:var(--red)}</style>")
    kr, md0 = res["クリギング"]["全体"], res["全体の中央値"]["全体"]
    rnd = d["成績"]["random"]["クリギング"]["全体"]
    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>実験 1 の結果：基準の方法</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&family=Noto+Sans+JP:wght@400;600&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
{style}
</head>
<body>
<header class="band">
<span class="tab">実験 1</span>
<h1>基準の方法で、支持層の深さを推定した</h1>
<div class="top">
<figure>
{chart(res, bands)}
<figcaption>場所で分けた交差検証での、支持層の深さの平均絶対誤差（MAE、m）。棒は 5 回の繰り返しの平均、ひげは 5 回の標準偏差。横軸は、答え合わせの地点から一番近い学習の地点までの距離。</figcaption>
</figure>
<div class="fig">
<div><b class="r">{kr["MAE"]["平均"]:.2f} m</b><span>クリギングの MAE（場所で分けた場合）。全体の中央値は {md0["MAE"]["平均"]:.2f} m</span></div>
<div><b>{rnd["MAE"]["平均"]:.2f} m</b><span>同じクリギングを、ランダムに分けて測った MAE。隣の孔が学習に入るため小さく出る</span></div>
<div><b>{kr["80% 区間に入った割合"]["平均"] * 100:.0f}%</b><span>クリギングの 80% 区間に、本当の値が入った割合</span></div>
</div>
</div>
</header>
<main class="band">
{body}
</main>
</body>
</html>
"""
    out = ROOT / "data" / "artifacts" / "exp1"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(out / "index.html", len(page) // 1024, "KB")


if __name__ == "__main__":
    main()
