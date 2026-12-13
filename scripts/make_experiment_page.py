"""実験計画（docs/experiment_plan.md）を、距離の帯ごとの面積の図と一緒に 1 枚の HTML にする。

使い方: python3 scripts/make_experiment_page.py   （先に scripts/plan_stats.py）
出力:   data/artifacts/experiment_plan/index.html

図の主張: 福岡市の面積の 4 割は、どの調査地点からも 1 km より遠い。誤差はこの距離の帯ごとに出す。
図が数えるもの: 福岡市の範囲に 100 m 間隔で置いた点のうち、最寄りの調査地点（福岡市の柱状図＋KuniJiban）
  までの距離がその帯に入る点の割合（%）。plan_stats.json の cover_both（累積）の差で求める。
"""
import json
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent


def bands(cov):
    c = [0.0, cov["250m"], cov["500m"], cov["1000m"], 1.0]
    names = ["0〜250 m", "250〜500 m", "500 m〜1 km", "1 km より遠い"]
    return [(n, (c[i + 1] - c[i]) * 100) for i, n in enumerate(names)]


def chart(rows):
    W, bh, gap, lab = 680, 26, 18, 150
    mx = max(v for _, v in rows)
    H = len(rows) * (bh + gap) + 24
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="最寄りの調査地点からの距離の帯ごとの、福岡市の面積の割合">']
    for i, (name, v) in enumerate(rows):
        y = i * (bh + gap) + 4
        w = max(2, (W - lab - 90) * v / mx)
        cls = "q" if i == len(rows) - 1 else "k"
        s.append(f'<text class="lb" x="{lab - 10}" y="{y + bh * 0.68:.1f}">{name}</text>'
                 f'<rect class="{cls}" x="{lab}" y="{y}" width="{w:.1f}" height="{bh}"/>'
                 f'<text class="val" x="{lab + w + 8:.1f}" y="{y + bh * 0.68:.1f}">{v:.1f}%</text>')
    s.append(f'<line class="ax" x1="{lab}" y1="0" x2="{lab}" y2="{H - 20}"/></svg>')
    return "".join(s)


def main():
    st = json.loads((ROOT / "data" / "derived" / "plan_stats.json").read_text(encoding="utf-8"))
    rows = bands(st["cover_both"])
    far = rows[-1][1]
    md = (ROOT / "docs" / "experiment_plan.md").read_text(encoding="utf-8")
    nexp = sum(1 for l in md.splitlines() if l.startswith("### 実験 ")) - 1  # 実験 0（データをそろえる）を除く
    body = markdown.markdown(md.split("\n", 2)[2], extensions=["tables"])
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    tpl = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"):tpl.index("</style>")] + (
        ".lb{font:14px Inter,'Noto Sans JP',sans-serif;fill:var(--ink);text-anchor:end}"
        ".val{font:600 14px Inter,sans-serif;fill:var(--ink)}.ax{stroke:var(--ink)}"
        ".k{fill:var(--slate)}.q{fill:var(--red)}</style>")
    html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>地盤推定 AI の実験計画</title>
<meta name="claude:search" content="福岡市の支持層の深さを推定する AI の実験計画。場所で分ける交差検証、距離の帯ごとの誤差、基準の方法（中央値・最寄り・距離の重み・クリギング）、勾配ブースティング、地形・地質・航空写真を足す実験。">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&family=Noto+Sans+JP:wght@400;600&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
{style}
</head>
<body>
<header class="band">
<span class="tab">実験計画</span>
<h1>地盤推定 AI の実験計画</h1>
<div class="top">
<figure>
{chart(rows)}
<figcaption>最寄りの調査地点（福岡市の柱状図と KuniJiban）からの距離の帯ごとの、福岡市の面積の割合。市の範囲に 100 m 間隔で置いた点で数えた。誤差はこの 4 つの帯ごとに出す。</figcaption>
</figure>
<div class="fig">
<div><b class="r">{far:.1f}%</b><span>どの調査地点からも 1 km より遠い面積の割合。この帯の誤差で、売り物にできるかを決める</span></div>
<div><b>{nexp} つ</b><span>学習の実験の数（データをそろえる実験 0 を除く）</span></div>
<div><b>{st["city_n50_reached"]} 件</b><span>福岡市の柱状図で、支持層（N 値 50 以上）の深さの答えがある地点（中央値 {st["city_n50_depth_median"]} m）</span></div>
</div>
</div>
</header>
<main class="band">
{body}
</main>
</body>
</html>
"""
    out = ROOT / "data" / "artifacts" / "experiment_plan"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(out / "index.html", len(html) // 1024, "KB", [f"{n}:{v:.1f}" for n, v in rows])


if __name__ == "__main__":
    main()
