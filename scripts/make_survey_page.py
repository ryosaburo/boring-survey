"""調べた結果の記事（docs/data_and_prior_work.md）を、本数の図と一緒に 1 枚の HTML にする。

使い方: python3 scripts/make_survey_page.py   （先に scripts/plan_stats.py）
出力:   data/artifacts/data_survey/index.html

図の主張: 九州地盤情報共有データベースから国総研が福岡地区で集めた本数は、手元の柱状図の約 15 倍ある。
図が数えるもの: ボーリング 1 本（1 地点）。福岡市 = 公開 PDF の件数（plan_stats.json の city_total）、
  KuniJiban = 福岡市内の地点（kuni_points）、九州 DB = 国総研資料の表の値 15,699（福岡地区の調査範囲の周辺。市の範囲だけではない）。
  出典: ~/research/ground-estimation-ai/sources/nilim-fukuoka-3d-jiban.txt 91 行目
"""
import json
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
KYUSHU_DB = 15699  # 国総研資料 ks1152_08.pdf 表（九州地盤情報共有データベース2018）
# 九州地盤情報共有データベース第 3 版の案内（2019）: sources/jgs-kyushu-2019-db-v3-chirashi.txt 35・50・91・95 行目
KYUSHU_FUKUOKA_PREF = 15680        # 第 1〜3 版の福岡県の合計（概数）
KYUSHU_PRICE_YEN = (55000, 19800, 19800)  # 第 1・2・3 版の税込み価格。第 3 版は第 1・2 版が要る


def chart(rows):
    W, bh, gap, lab = 680, 26, 18, 255
    mx = max(v for _, v, _ in rows)
    H = len(rows) * (bh + gap) + 24
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="使えるボーリングの本数の比較">']
    for i, (name, v, cls) in enumerate(rows):
        y = i * (bh + gap) + 4
        w = max(2, (W - lab - 90) * v / mx)
        s.append(f'<text class="lb" x="{lab - 10}" y="{y + bh * 0.68:.1f}">{name}</text>'
                 f'<rect class="{cls}" x="{lab}" y="{y}" width="{w:.1f}" height="{bh}"/>'
                 f'<text class="val" x="{lab + w + 8:.1f}" y="{y + bh * 0.68:.1f}">{v:,} 本</text>')
    s.append(f'<line class="ax" x1="{lab}" y1="0" x2="{lab}" y2="{H - 20}"/></svg>')
    return "".join(s)


def main():
    st = json.loads((ROOT / "data" / "derived" / "plan_stats.json").read_text(encoding="utf-8"))
    nc, nk = st["city_total"], st["kuni_points"]
    rows = [("福岡市の柱状図 PDF", nc, "c"), ("KuniJiban（福岡市内）", nk, "k"),
            ("九州地盤情報共有 DB（福岡地区）", KYUSHU_DB, "q")]
    ratio = KYUSHU_DB / (nc + nk)
    sec2 = (ROOT / "docs" / "data_and_prior_work.md").read_text(encoding="utf-8").split("## 2.")[1].split("## 3.")[0]
    ndata = sum(1 for l in sec2.splitlines() if l.startswith("| ")) - 1  # 見出しの行を除く
    md = (ROOT / "docs" / "data_and_prior_work.md").read_text(encoding="utf-8")
    body = markdown.markdown(md, extensions=["tables"])
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    body = re.sub(r"&lt;(https?://[^&]+)&gt;", r'<a href="\1">\1</a>', body)
    body = re.sub(r'<a href="(https?://[^"]+)">', r'<a href="\1" target="_blank" rel="noopener">', body)
    tpl = (ROOT / "scripts" / "plan_page.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"):tpl.index("</style>")] + (
        ".lb{font:14px Inter,'Noto Sans JP',sans-serif;fill:var(--ink);text-anchor:end}"
        ".val{font:600 14px Inter,sans-serif;fill:var(--ink)}.ax{stroke:var(--ink)}"
        ".c{fill:var(--red)}.k{fill:var(--slate)}.q{fill:var(--mut)}"
        "main a{color:var(--slate);overflow-wrap:anywhere}</style>")
    html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>地盤推定 AI に使えるデータと先行研究</title>
<meta name="claude:search" content="福岡市の地盤を推定する AI のために、ボーリング以外に使える公開データ（治水地形分類図・土地条件図・明治期の低湿地・地質図・旧版地図・標高）とその利用条件、先行研究（支持層深度の機械学習、地形からの基盤深度、古地図と DEM、柱状図の言語モデル、空間交差検証）をまとめた記事。">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&family=Noto+Sans+JP:wght@400;600&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
{style}
</head>
<body>
<header class="band">
<span class="tab">調べた結果</span>
<h1>地盤推定 AI に使えるデータと先行研究</h1>
<div class="top">
<figure>
{chart(rows)}
<figcaption>使えるボーリングの本数（1 本 = 1 地点）。九州地盤情報共有 DB は、国総研が福岡地区の 3 次元地盤モデルのために集めた本数で、調査範囲の周辺を含む（福岡市の範囲だけの本数ではない）。</figcaption>
</figure>
<div class="fig">
<div><b class="r">約 {ratio:.0f} 倍</b><span>九州地盤情報共有 DB の本数 ÷ 手元の本数（{nc + nk:,} 本）。購入は 3 枚で {sum(KYUSHU_PRICE_YEN):,} 円（税込み）。商用に使えるかは未確認</span></div>
<div><b>{ndata} 種類</b><span>ボーリングも含め、表に並べた公開データの数</span></div>
<div><b>{st["cover_both"]["500m"] * 100:.1f}%</b><span>手元の調査地点から 500 m 以内に入る福岡市の面積の割合。評価は場所で分けて行う</span></div>
</div>
</div>
</header>
<main class="band">
{body}
</main>
</body>
</html>
"""
    out = ROOT / "data" / "artifacts" / "data_survey"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(out / "index.html", len(html) // 1024, "KB", f"ratio={ratio:.2f}")


if __name__ == "__main__":
    main()
