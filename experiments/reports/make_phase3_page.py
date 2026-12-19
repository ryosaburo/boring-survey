"""第 3 期（E35〜E37）の結果のページ。数字は保存した結果から読む。
入力: E35_split_compare/results/summary.json、E36_near_band/results/near_band.json、E37_aerial/results/compare_spatial.json・compare_ward.json、
      E12_error_analysis/results/analysis_E34_avg3_xp.json・analysis_E37_*.json
出力: experiments/reports/phase3/index.html"""
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1]
J = lambda p: json.loads((E / p).read_text(encoding="utf-8"))  # noqa: E731
S = J("E35_split_compare/results/summary.json")
N = J("E36_near_band/results/near_band.json")["帯"]
CS, CW = J("E37_aerial/results/compare_spatial.json"), J("E37_aerial/results/compare_ward.json")
deep = {r: J(f"E12_error_analysis/results/analysis_{r.replace('/', '_')}.json")["本当の深さの帯"]["20 m 超"]["MAE"]
        for r in ("E34/avg3_xp", "E37/img_now", "E37/img_old", "E37/img_all")}
T = S["東京の条件"]

def bar(v, mx, col="#2a6fb0"):
    return f'<span class=bar style="width:{v / mx * 100:.1f}%;background:{col}"></span>'

f1 = "".join(f'<tr><td>{k}</td><td class=b>{bar(v["MAE"]["平均"], 5)}</td><td class=n>{v["MAE"]["平均"]:.2f} ± {v["MAE"]["標準偏差"]:.2f}</td>'
             f'<td class=n>{v["50 m 以内に学習の孔がある割合"] * 100:.0f}%</td><td class=n>{v["同じ工事の孔が学習にある割合"] * 100:.0f}%</td></tr>'
             for k, v in S["分け方"].items())
f2 = "".join(f'<tr><td>{k}</td><td class=n>{v["地点"]}</td><td class=b>{bar(v["MAE"], 6)}</td><td class=n>{v["MAE"]:.2f}</td>'
             f'<td class=b>{bar(v["中身をそろえた MAE"], 6, "#8a6fb0")}</td><td class=n>{v["中身をそろえた MAE"]:.2f}</td>'
             f'<td class=n>{v["柔らかい層がある割合"] * 100:.0f}%</td><td class=n>{v["250 m 以内の別の工事の孔との深さの差"]["平均（m）"]:.2f}</td></tr>' for k, v in N.items())
lab = {"E37/img_now": "今の写真", "E37/img_old": "古い写真（3 時期）", "E37/img_all": "4 時期すべて"}
D = CS["基準との差（基準 − run、正なら run のほうが小さい）"]
def dot(m, sd, lo=-0.25, hi=0.25):
    x = lambda v: (v - lo) / (hi - lo) * 100  # noqa: E731
    return (f'<span class=axis style="left:{x(0):.1f}%"></span><span class=ci style="left:{x(m - sd):.1f}%;width:{x(m + sd) - x(m - sd):.1f}%"></span>'
            f'<span class=dot style="left:calc({x(m):.1f}% - 5px)"></span>')
f3 = "".join(f'<tr><td>{lab[r]}</td><td class=plot>{dot(D[r]["全体"]["平均"], D[r]["全体"]["標準偏差"])}</td><td class=n>{D[r]["全体"]["平均"]:+.3f} ± {D[r]["全体"]["標準偏差"]:.3f}（{D[r]["全体"]["下がった回数"]}）</td>'
             f'<td class=n>{CW["MAE"][r]["全体"]["平均"]:.2f}</td><td class=n>{deep[r]:.2f}</td></tr>' for r in lab)
base = CS["MAE"]["E34/avg3_xp"]["全体"]["平均"]
page = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>支持層の深さの推定 第 3 期の結果（分け方・近い帯・空中写真）</title><style>
body{{font-family:system-ui,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;color:#1d2433;line-height:1.75}} main{{max-width:980px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:28px;line-height:1.35}} h2{{font-size:21px;margin-top:1.8em;border-top:1px solid #dde;padding-top:.8em}}
table{{border-collapse:collapse;font-size:14px;width:100%}} td,th{{padding:5px 8px;border-bottom:1px solid #e6e8ee;text-align:left}} .n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
td.b{{width:22%}} .bar{{display:inline-block;height:14px;border-radius:0 3px 3px 0}} .claim{{background:#eef1f5;padding:10px 14px;border-radius:6px;font-size:14px;margin:8px 0}}
td.plot{{position:relative;width:36%;height:26px}} .axis{{position:absolute;top:2px;bottom:2px;border-left:1px solid #889}} .ci{{position:absolute;top:12px;height:2px;background:#2a6fb0}}
.dot{{position:absolute;top:8px;width:10px;height:10px;border-radius:50%;background:#2a6fb0}} .sub{{color:#556;font-size:14px}}
</style></head><body><main>
<p class=sub>福岡市の支持層（N 値 50）の深さの推定　第 3 期の結果（2026-12-15）</p>
<h1>ランダムに分けると MAE は {S["分け方"]["ランダム"]["MAE"]["平均"]:.2f} m まで下がるが、それは 50 m 以内の孔の分。空中写真では下がらなかった</h1>
<p>いまのいちばん（3 つのモデルの平均、工事＋1 km ブロックで分けた 576 地点）の MAE は {base:.2f} m。今回は、分け方だけを変えた値を並べ（E35）、近い帯の誤差の内訳を数え（E36）、空中写真を足した（E37）。</p>

<h2>図 1　分け方だけを変えた MAE（E35）</h2>
<div class=claim><b>この図の主張：</b>ランダムに分けると {S["分け方"]["工事＋ブロック（今）"]["MAE"]["平均"] - S["分け方"]["ランダム"]["MAE"]["平均"]:.2f} m 下がった。同じ工事の孔が半分ある「ブロックだけ」でもほとんど下がらないので、下がった分は 50 m 以内の孔による。<br>
<b>数えているもの：</b>1 行が分け方。棒は MAE（m、5 回の平均、端は 5 m）。% は答え合わせの (回, 地点) のうち、50 m 以内に学習の孔がある割合と、同じ工事の孔が学習にある割合。</div>
<table><tr><th>分け方</th><th>MAE</th><th class=n>MAE（m）</th><th class=n>50 m 以内</th><th class=n>同じ工事</th></tr>{f1}</table>
<p>東京の先行研究の条件（入力は位置と標高だけ、ランダム 7:2:1、20 回）にそろえると {T["lgb"]["平均"]:.2f} ± {T["lgb"]["標準偏差"]:.2f} m、本当の深さが 6〜12 m の地点だけで {T["lgb_6_12"]["平均"]:.2f} m であった（論文は 1.26 m）。福岡の深さの標準偏差は {T["深さの標準偏差（全地点）"]} m で、6〜12 m の地点は {T["深さ 6〜12 m の地点の割合"] * 100:.0f}% しかない。</p>

<h2>図 2　学習の地点からの距離の帯ごとの MAE（E36）</h2>
<div class=claim><b>この図の主張：</b>近い帯の MAE が高いのは、下に柔らかい層がある地点と、すぐ隣でも深さが違う地点が多いため。中身をそろえると、遠い帯のほうが高い。<br>
<b>数えているもの：</b>1 行が距離の帯（その回の学習の市内の地点までの距離の 5 回の平均）。青は MAE、紫は柔らかい層 × 深さの帯の割合を全地点にそろえた MAE（端は 6 m）。右端は 250 m 以内の別の工事の孔との深さの差の平均（m）。</div>
<table><tr><th>帯</th><th class=n>地点</th><th>MAE</th><th class=n></th><th>そろえた MAE</th><th class=n></th><th class=n>柔らかい層</th><th class=n>隣の孔との差</th></tr>{f2}</table>

<h2>図 3　空中写真を足した差（E37）</h2>
<div class=claim><b>この図の主張：</b>今の写真・古い写真・すべての、どれを足しても MAE は下がらず、区をまるごと抜いた交差検証と 20 m より深い地点では上がった。<br>
<b>数えているもの：</b>1 行が run。点は基準（いまのいちばん、{base:.2f} m）との差の 5 回の平均（m、右ほど下がった、端は ±0.25）、線は ±1 標準偏差。右の 2 列は区の MAE（基準 {CW["MAE"]["E34/avg3_xp"]["全体"]["平均"]:.2f}）と、本当の深さが 20 m を超える地点の MAE（基準 {deep["E34/avg3_xp"]:.2f}）。</div>
<table><tr><th>足した写真</th><th>差</th><th class=n>差（m）</th><th class=n>区</th><th class=n>20 m 超</th></tr>{f3}</table>
<p>写真は地理院タイル（今・1974〜78・1961〜69・1945〜50 年）を、学習済みの画像のモデル（DINOv2 small）で数値の列にし、福岡市の 250 m の格子の画像だけで主成分に縮めた（答えは使っていない）。</p>

<h2>次</h2>
<ul><li>20 m より深い地点の 80% 区間を、深さの帯ごとに作る（E38）。</li>
<li>支持層の定義（N 値 50 が下 3 m も続く最初の深さ）を変えるかは、まだ決まっていない。下に柔らかい層がある地点の外れは、定義で扱いが変わる。</li></ul>
<p class=sub>作り方：experiments/reports/make_phase3_page.py。台帳：experiments/LEDGER.md の E35〜E37。</p>
</main></body></html>"""
(Path(__file__).parent / "phase3").mkdir(exist_ok=True)
(Path(__file__).parent / "phase3/index.html").write_text(page, encoding="utf-8")
