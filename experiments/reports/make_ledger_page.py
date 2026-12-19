"""実験の台帳（experiments/LEDGER.md）を、主な run の MAE の図と一緒に 1 枚の HTML にする。

使い方: uv run python experiments/reports/make_ledger_page.py   （先に lib/compare.py で reports/compare_all_spatial.json を作る）
出力:   data/artifacts/ledger/index.html

図の主張: 産総研の層の境目の深さを足した LightGBM（E05・E08）が、全地点でも 1 km より遠い土地でも誤差が最も小さい。
図が数えるもの: 場所と工事で分けた交差検証での支持層の深さの MAE（m）。答え合わせの地点（福岡市内で支持層に届いた地点）
  1 つにつき誤差 1 つ。棒 = 5 回の平均、ひげ = 5 回の標準偏差。左は全地点、右は 1 km より遠い帯の地点。
"""
import json
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
SHOW = [("E01/median_city", "E01 全体の中央値"), ("E01/kriging_city", "E01 クリギング（基準）"), ("E01/kriging_all", "E01 クリギング（周りも）"),
        ("E02/base_all", "E02 LightGBM 近くの地点"), ("E03/terrain_all", "E03 ＋地形"), ("E05/gsj20_all", "E05 ＋層の境目の深さ"),
        ("E08/conflog_spatial", "E08 ＋区間の直し（今のいちばん）")]


def panel(res, group, x0, w, title, n):
    bh, gap, top, xmax = 22, 10, 40, 8.0
    s = [f'<text class="pt" x="{x0}" y="18">{title}（{n:.0f} 地点）</text>']
    for v in range(0, 9, 2):
        x = x0 + w * v / xmax
        s.append(f'<line class="grid" x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{top + len(SHOW) * (bh + gap)}"/>'
                 f'<text class="ty" x="{x:.1f}" y="{top + len(SHOW) * (bh + gap) + 16}">{v}</text>')
    for i, (key, _) in enumerate(SHOW):
        y = top + i * (bh + gap)
        mu, sd = res[key][group]["平均"], res[key][group]["標準偏差"]
        cls = "best" if key.startswith(("E05", "E08")) else ("ref" if "median" in key else "m")
        s.append(f'<rect class="{cls}" x="{x0}" y="{y}" width="{w * mu / xmax:.1f}" height="{bh}"/>'
                 f'<line class="err" x1="{x0 + w * (mu - sd) / xmax:.1f}" y1="{y + bh / 2}" x2="{x0 + w * (mu + sd) / xmax:.1f}" y2="{y + bh / 2}"/>'
                 f'<text class="val" x="{x0 + w * (mu + sd) / xmax + 6:.1f}" y="{y + bh * 0.72:.1f}">{mu:.2f}</text>')
    return s


def chart(res, n):
    W, lab, pw = 820, 270, 210
    H = 40 + len(SHOW) * 32 + 40
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="主な run の支持層の深さの MAE">']
    for i, (_, label) in enumerate(SHOW):
        s.append(f'<text class="lb" x="{lab - 10}" y="{40 + i * 32 + 16}">{label}</text>')
    s += panel(res, "全体", lab, pw, "全地点", n["全体"])
    s += panel(res, "1 km より遠い", lab + pw + 70, pw, "1 km より遠い", n["1 km より遠い"])
    s.append(f'<text class="ty" x="{lab + pw + 35}" y="{H - 4}">MAE (m)</text></svg>')
    return "".join(s)


def main():
    c = json.loads((ROOT / "experiments" / "reports" / "compare_all_spatial.json").read_text(encoding="utf-8"))
    res, n = c["MAE"], c["答え合わせの数（回の平均）"]
    best, ref = res["E08/conflog_spatial"], res["E01/kriging_city"]
    cov = c["80% 区間に入った割合（全体）"]["E08/conflog_spatial"]
    md = (ROOT / "experiments" / "LEDGER.md").read_text(encoding="utf-8")
    body = markdown.markdown(md.split("\n", 2)[2], extensions=["tables"])
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    tpl = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"):tpl.index("</style>")] + (
        ".lb{font:13px Inter,'Noto Sans JP',sans-serif;fill:var(--ink);text-anchor:end}.pt{font:600 13px Inter,'Noto Sans JP',sans-serif;fill:var(--ink)}"
        ".ty{font:11px Inter,sans-serif;fill:var(--mut);text-anchor:middle}.val{font:600 12px Inter,sans-serif;fill:var(--ink)}"
        ".grid{stroke:#e3e3e3}.err{stroke:var(--ink);stroke-width:1.5}.m{fill:var(--slate)}.ref{fill:#b9bec4}.best{fill:var(--red)}"
        ".top{grid-template-columns:1fr!important}.top figure{max-width:840px}</style>")
    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>支持層の深さの推定：実験の台帳（E00〜E10）</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&family=Noto+Sans+JP:wght@400;600&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
{style}
</head>
<body>
<header class="band">
<span class="tab">E00〜E10</span>
<h1>地層の境目の深さを足すと、誤差が下がった</h1>
<div class="top">
<figure>
{chart(res, n)}
<figcaption>場所と工事で分けた交差検証での、支持層の深さの平均絶対誤差（MAE、m）。棒は 5 回の平均、ひげは 5 回の標準偏差。どの run も同じ答え合わせの地点（福岡市内で支持層に届いた地点）・同じ組で比べた。「1 km より遠い」は、学習の組にある福岡市内の地点から 1 km より遠い答え合わせの地点。E08 の推定は E05 と同じ特徴で、パラメータを選ぶ内側の分け方と区間の作り方だけが違う。</figcaption>
</figure>
<div class="fig">
<div><b class="r">{best["全体"]["平均"]:.2f} m</b><span>今のいちばん（E08）の全地点の MAE。基準のクリギングは {ref["全体"]["平均"]:.2f} m</span></div>
<div><b>{best["1 km より遠い"]["平均"]:.2f} m</b><span>同じ run の、1 km より遠い土地の MAE。基準は {ref["1 km より遠い"]["平均"]:.2f} m</span></div>
<div><b>{cov:.3f}</b><span>80% 区間に本当の値が入った割合（目標 0.80）</span></div>
</div>
</div>
</header>
<main class="band">
{body}
</main>
</body>
</html>
"""
    out = ROOT / "data" / "artifacts" / "ledger"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(out / "index.html", len(page) // 1024, "KB")


if __name__ == "__main__":
    main()
