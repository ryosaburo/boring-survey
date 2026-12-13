"""実験 2・3 の結果（experiments/reports/exp2_3_results.md）を、方法ごとの MAE の図と一緒に 1 枚の HTML にする。

使い方: uv run python experiments/reports/make_exp23_page.py
出力:   data/artifacts/exp23/index.html

図の主張: 地形を足した LightGBM は、調査地点から 1 km より遠い土地で誤差が最も小さい。
図が数えるもの: 場所と工事で分けた交差検証での支持層の深さの MAE（m）。答え合わせの地点（福岡市内で支持層に届いた地点）
  1 つにつき誤差 1 つ。棒 = 5 回の平均、ひげ = 5 回の標準偏差。左は全地点、右は 1 km より遠い帯の地点。
"""
import json
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]


def panel(res, group, x0, w, title, n):
    names = list(res)
    bh, gap, lab, top = 22, 10, 0, 40
    xmax = 8.0
    s = [f'<text class="pt" x="{x0}" y="18">{title}（{n} 地点）</text>']
    for v in range(0, 9, 2):
        x = x0 + w * v / xmax
        s.append(f'<line class="grid" x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{top + len(names) * (bh + gap)}"/>'
                 f'<text class="ty" x="{x:.1f}" y="{top + len(names) * (bh + gap) + 16}">{v}</text>')
    for i, nm in enumerate(names):
        y = top + i * (bh + gap)
        mu, sd = res[nm][group]["平均"], res[nm][group]["標準偏差"]
        cls = "best" if "地形（周りも）" in nm else ("ref" if "中央値" in nm else "m")
        s.append(f'<rect class="{cls}" x="{x0}" y="{y}" width="{w * mu / xmax:.1f}" height="{bh}"/>'
                 f'<line class="err" x1="{x0 + w * (mu - sd) / xmax:.1f}" y1="{y + bh / 2}" x2="{x0 + w * (mu + sd) / xmax:.1f}" y2="{y + bh / 2}"/>'
                 f'<text class="val" x="{x0 + w * (mu + sd) / xmax + 6:.1f}" y="{y + bh * 0.72:.1f}">{mu:.2f}</text>')
    return s


def chart(res, n):
    names = list(res)
    W, lab, pw = 760, 250, 200
    H = 40 + len(names) * 32 + 40
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="方法ごとの支持層の深さの MAE">']
    for i, nm in enumerate(names):
        s.append(f'<text class="lb" x="{lab - 10}" y="{40 + i * 32 + 16}">{nm}</text>')
    s += panel(res, "全体", lab, pw, "全地点", n["全体"])
    s += panel(res, "1 km より遠い", lab + pw + 60, pw, "1 km より遠い", n["1 km より遠い"])
    s.append(f'<text class="ty" x="{lab + pw + 30}" y="{H - 4}">MAE (m)</text></svg>')
    return "".join(s)


def main():
    c = json.loads((ROOT / "data" / "derived" / "compare_spatial.json").read_text(encoding="utf-8"))
    res, n = c["MAE"], c["答え合わせの数（5 回の平均）"]
    best = res["LightGBM ＋地形（周りも）"]
    ref = res["クリギング（市内だけで学習）"]
    md = (ROOT / "experiments" / "reports" / "exp2_3_results.md").read_text(encoding="utf-8")
    body = markdown.markdown(md.split("\n", 2)[2], extensions=["tables"])
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    tpl = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"):tpl.index("</style>")] + (
        ".lb{font:13px Inter,'Noto Sans JP',sans-serif;fill:var(--ink);text-anchor:end}.pt{font:600 13px Inter,'Noto Sans JP',sans-serif;fill:var(--ink)}"
        ".ty{font:11px Inter,sans-serif;fill:var(--mut);text-anchor:middle}.val{font:600 12px Inter,sans-serif;fill:var(--ink)}"
        ".grid{stroke:#e3e3e3}.err{stroke:var(--ink);stroke-width:1.5}.m{fill:var(--slate)}.ref{fill:#b9bec4}.best{fill:var(--red)}"
        ".top{grid-template-columns:1fr!important}.top figure{max-width:780px}</style>")
    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>実験 2・3 の結果：周りのデータ、LightGBM、地形</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&family=Noto+Sans+JP:wght@400;600&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
{style}
</head>
<body>
<header class="band">
<span class="tab">実験 2・3</span>
<h1>地形を足すと、調査地点から遠い土地の誤差が下がった</h1>
<div class="top">
<figure>
{chart(res, n)}
<figcaption>場所と工事で分けた交差検証での、支持層の深さの平均絶対誤差（MAE、m）。棒は 5 回の平均、ひげは 5 回の標準偏差。どの方法も同じ答え合わせの地点（福岡市内）・同じ組で比べた。「1 km より遠い」は、学習の組にある福岡市内の地点から 1 km より遠い答え合わせの地点。</figcaption>
</figure>
<div class="fig">
<div><b class="r">{best["1 km より遠い"]["平均"]:.2f} m</b><span>LightGBM ＋地形（周りも学習）の、1 km より遠い土地の MAE。クリギング（市内だけ）は {ref["1 km より遠い"]["平均"]:.2f} m</span></div>
<div><b>{best["全体"]["平均"]:.2f} m</b><span>同じ方法の全地点の MAE。クリギング（市内だけ）は {ref["全体"]["平均"]:.2f} m</span></div>
<div><b>0 件</b><span>答え合わせの地点のうち、同じ工事の孔が学習の側にあった数（5 回 × 5 組）</span></div>
</div>
</div>
</header>
<main class="band">
{body}
</main>
</body>
</html>
"""
    out = ROOT / "data" / "artifacts" / "exp23"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(out / "index.html", len(page) // 1024, "KB")


if __name__ == "__main__":
    main()
