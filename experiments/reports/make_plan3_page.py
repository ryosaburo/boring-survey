"""第 3 期の実験の計画のページ。数字は保存した結果から読む。
入力: experiments/reports/exp1_results.md（E01 の分け方の比べ。表の行をそのまま読む）、
      experiments/E34_restore_flag/results/compare_base_spatial.json、
      experiments/E12_error_analysis/results/analysis_E30_avg3_xp.json
出力: experiments/reports/plan3/index.html"""
import json
import re
from pathlib import Path

R = Path(__file__).resolve().parent
E = R.parent
md = (R / "exp1_results.md").read_text(encoding="utf-8")
split = {}
for lab in ("場所と工事で分ける", "場所だけで分ける", "ランダム"):
    m = re.search(r"\| %s \| ([\d.]+) \| ([\d.]+) \| ([\d.]+)%% \|" % lab, md)
    split[lab] = (float(m.group(1)), float(m.group(3)))
C = json.loads((E / "E34_restore_flag/results/compare_base_spatial.json").read_text(encoding="utf-8"))
mae = C["MAE"]["E34/avg3_xp"]
bands = [(k, mae[k]["平均"]) for k in ("0〜250 m", "250〜500 m", "500 m〜1 km", "1 km より遠い")]
A = json.loads((E / "E12_error_analysis/results/analysis_E30_avg3_xp.json").read_text(encoding="utf-8"))
X = A["本当の深さの帯 × 支持層の下の柔らかい層"]
soft, deep = X["10 m 以下・柔らかい層あり"], A["本当の深さの帯"]["20 m 超"]

mx = 6.0
bars = "".join(f'<div class=row><span class=lab>{k}</span><span class=bar style="width:{v / mx * 60:.1f}%"></span><span class=v>{v:.2f} m</span><span class=leak>{p:.1f}%</span></div>'
               for k, (v, p) in split.items())
bandrows = "".join(f"<tr><td>{k}</td><td class=n>{v:.2f}</td></tr>" for k, v in bands)

page = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>支持層の深さの推定 第 3 期の実験の計画</title><style>
body{{font-family:system-ui,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;color:#1d2433;line-height:1.75}} main{{max-width:960px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:28px;line-height:1.35}} h2{{font-size:21px;margin-top:1.8em;border-top:1px solid #dde;padding-top:.8em}} h3{{font-size:17px;margin-bottom:.2em}}
table{{border-collapse:collapse;font-size:14px;margin:6px 0}} td,th{{padding:4px 10px;border-bottom:1px solid #e6e8ee;text-align:left;vertical-align:top}} .n{{text-align:right;font-variant-numeric:tabular-nums}}
.claim{{background:#eef1f5;padding:10px 14px;border-radius:6px;font-size:14px}} .row{{display:flex;align-items:center;gap:10px;margin:6px 0;font-size:14px}}
.lab{{width:170px}} .bar{{display:inline-block;height:16px;background:#2a6fb0;border-radius:0 4px 4px 0}} .v{{width:70px;font-variant-numeric:tabular-nums}} .leak{{color:#556;font-variant-numeric:tabular-nums}}
.card{{border:1px solid #dde;border-radius:8px;padding:6px 16px 10px;margin:14px 0}} .tag{{font-size:12px;background:#ffe9a8;border-radius:4px;padding:1px 6px;margin-left:6px}} .sub{{color:#556;font-size:14px}}
</style></head><body><main>
<p class=sub>福岡市の支持層（N 値 50）の深さの推定　第 3 期の実験の計画（2026-12-15）</p>
<h1>分け方を並べて先行研究と同じ物差しの数字を出し、画像は「20 m より深い地点」を下げられるかで試す</h1>
<p>いまのいちばんは、工事と 1 km 四方のブロックで分けた交差検証（576 地点）で MAE {C["MAE"]["E34/avg3_xp"]["全体"]["平均"]:.2f} m。誤差は、10 m 以下で下に柔らかい層がある {soft["地点"]} 地点（MAE {soft["MAE"]:.2f} m、深く推定）と、20 m より深い {deep["地点"]} 地点（MAE {deep["MAE"]:.2f} m、浅く推定）に集まっている（表を直す前の 571 地点で数えた）。</p>

<h2>前提：分け方で MAE はどれだけ変わるか（第 1 期の記録）</h2>
<div class=claim><b>この図の主張：</b>ランダムに分けると、答え合わせの地点の 6 割で 50 m 以内に学習の孔が入り、MAE は場所と工事で分けた値より {split["場所と工事で分ける"][0] - split["ランダム"][0]:.2f} m 下がった。<br>
<b>数えているもの：</b>1 行が分け方。棒はクリギングの MAE（m、第 1 期の 709 地点、5 回の平均）。右の % は 50 m 以内に学習の孔がある答え合わせの地点の割合。いまのモデルではまだ数えていない。</div>
{bars}
<p>東京の先行研究（MAE 1.26 m、地層区分も入れて 0.86 m）は、942 地点をランダムに 7:2:1 に分けた値で、深さは 6〜12 m に集まっている。福岡の数字と並べるには、同じモデルで分け方だけを変えた数字と、深さの範囲をそろえた数字が要る。</p>

<h2>実験の順番</h2>

<div class=card><h3>E35　分け方を変えて並べる<span class=tag>先にやる・約 1 時間</span></h3>
<p>同じモデル（3 つのモデルの平均）で、答え合わせの地点はそのまま、分け方だけを変える。</p>
<table><tr><th>run</th><th>分け方</th><th>何が分かるか</th></tr>
<tr><td>random</td><td>地点をランダムに 5 組</td><td>先行研究と同じ物差しの値</td></tr>
<tr><td>project</td><td>工事でまとめ、ブロックは使わない</td><td>同じ工事の孔のリークと、近くの別の工事の孔による差を分ける</td></tr>
<tr><td>block（今）</td><td>工事＋1 km ブロック</td><td>まだ誰も掘っていない土地の値（{C["MAE"]["E34/avg3_xp"]["全体"]["平均"]:.2f} m）</td></tr>
<tr><td>tokyo</td><td>入力を緯度・経度・標高だけ、ランダム 7:2:1</td><td>東京の論文の条件にそろえた値。深さ 6〜12 m の地点だけの MAE も出す</td></tr></table>
<p>どの run も、50 m 以内に学習の孔がある割合と、同じ工事の孔が学習にある割合を数えて並べる。採用・不採用は決めない（物差しを並べる実験）。</p>
<p><b>決めてほしいこと：</b>どちらを主の数字にするか。勧めは、使い方（工事の無い土地の推定）に合う「工事＋ブロック」を主にし、ランダムは先行研究と比べるための値として並べること。ランダムの値は、近くに同じ工事の孔があるときの値で、新しい土地では出ない。</p></div>

<div class=card><h3>E36　近い帯で誤差が上がる理由を数える<span class=tag>モデルは回さない・数分</span></h3>
<p>いまのいちばんの MAE は、学習の地点までの距離の帯で次のとおり（576 地点）。0〜250 m の帯が 1 km より遠い帯より {bands[0][1] - bands[3][1]:.1f} m 高い。</p>
<table><tr><th>距離の帯</th><th class=n>MAE（m）</th></tr>{bandrows}</table>
<p>近い帯に、埋立地・旧水部や、下に柔らかい層がある地点が多いからかを、帯 × 地形 × 深さの帯 × 柔らかい層の掛け合わせで数える。近い孔どうしの深さの差（別の工事、50 m 以内で平均 3.79 m）と並べ、近い帯の誤差のうち、どれだけが隣の孔でも違う分かを出す。</p></div>

<div class=card><h3>E37　空中写真・古い写真を入力に足す<span class=tag>準備に 1〜2 日</span></h3>
<p>使うもの（どれも地理院タイルで無料、出典を書けば商用も可）：今の空中写真、1974〜78 年、1961〜69 年、1945〜50 年の空中写真。古い写真には、埋め立てる前の海岸線や、埋まる前の谷・川・田が写っている。</p>
<p>作り方：地点のまわり（250 m・1 km 四方）の画像を、学習済みの画像のモデル（DINOv2 など）で数値の列にし、主成分の 16 列に縮めて、今の特徴に足す。主成分は答えを使わず、地図の格子の画像で作る（答え合わせの地点の情報が入らない）。答え（深さ）で画像のモデルを学習し直すのは、地点が 800 ほどで足りないのでしない。</p>
<p>見るもの：全体の MAE に加えて、20 m より深い地点と、近い帯の MAE。決まりは今と同じ（差 ＞ 5 回の標準偏差、4/5 以上、区で上がらない）。</p>
<p>気をつけること：明治期の低湿地（E19）、J-SHIS（E07）、シームレス地質図（E09）は試して下がらなかった。地形と衛星だけのモデルは、アルバータの比べではどの地域でも最下位で、近くの孔の値を足して初めて下がった。画像は近くの孔の特徴の上に足す形でしか試さない。GPU は共用の A100（空きは 1 枚、約 22 GB）。torch を uv で入れる。</p></div>

<div class=card><h3>E38　20 m より深い地点<span class=tag>E36 のあと</span></h3>
<p>スウェーデンの基盤深度（30 m より深い所で不確かさを過小に見積もる）とアルバータ（深い所を浅く推定）でも、同じ向きの外れが出ている。E37 の画像で深さの帯ごとの MAE が変わるかを見たうえで、80% 区間を深さの帯ごとに分けて作る（今は距離の帯ごと）。近くの孔の特徴は第 2 期の E13・E23・E27 で試したので、同じものは回さない。</p></div>

<div class=card><h3>あとで考えること</h3>
<ul><li>支持層の定義を「N 値 50 が下 3 m も続く最初の深さ」に変えるか（下に柔らかい層がある地点の外れはこれで扱いが変わる）。まだ決まっていない。</li>
<li>Kaggle Georisk2023（CPT と孔から 3 次元の地層）や Zindi Rhea（試料の無い場所の推定）と同じ形の問題を、福岡の公開データで作る。</li>
<li>テスト用の 140 地点で 1 回だけ確かめる時期。</li></ul></div>

<p class=sub>資料：先行研究のまとめ https://claude.ai/artifact/KCSHNhnLb5N49Rcj6CeQVb 。作り方：experiments/reports/make_plan3_page.py。</p>
</main></body></html>"""
(R / "plan3").mkdir(exist_ok=True)
(R / "plan3/index.html").write_text(page, encoding="utf-8")
print(R / "plan3/index.html")
