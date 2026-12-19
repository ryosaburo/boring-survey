# 福岡市 地質調査（ボーリング）柱状図の読み取りデータ

作成日: {day}
数はすべて scripts/export_release.py が、このフォルダのデータから数えた。

## 中身

| ファイル | 中身 |
|---|---|
| boreholes.json | 1 地点 = 1 要素。地点の情報・層（layers）・標準貫入試験（spt）を入れ子で持つ |
| boreholes.csv | 地点の表（1 行 = 1 地点） |
| layers.csv | 層の表（1 行 = 1 層）。id で地点につながる |
| spt.csv | 標準貫入試験の表（1 行 = 1 試験）。id で地点につながる |

CSV は Excel で開けるよう BOM 付きの UTF-8。

- 地点: {s[n]} 件（PDF の系統 A {s[cls][A]} 件・B {s[cls][B]} 件・C {s[cls][C]} 件）
- 層: {s[layers]} 行、標準貫入試験: {s[spt]} 行

## 作り方

福岡市オープンデータの柱状図 PDF（1 地点 = 1 PDF）を 300 dpi の画像にし、Claude が画像だけを見て読み取った。
PDF の文字層は読み取りに使っていない（確かめるためだけに使った）。

- 読み取ったモデル: Claude Opus 5.5 が {s[model][claude-opus-5-5]} 件、Claude Sonnet 5.5 が {s[model][claude-sonnet-5-5]} 件（read_by の欄）。はじめ Sonnet 5.5 で読んだ A の 91 件は Opus 5.5 で読み直して置き換えた（Sonnet の 1 組が試験の深度を 0.70 m ずらして記録し、50 回打ち止めの試験で最後の区間の打撃回数を落としていたため。比べ方は scripts/compare_reads.py）
- PDF の系統: A = 文字層が正しい、B = 文字層が化けている、C = スキャン画像で文字層がない

## どこまで確かめたか（check の欄）

| check | 件数 | 意味 |
|---|---|---|
| text_match | {s[check][text_match]} | 読んだ数値（層の下端・試験の深度・打撃回数・標高・総掘進長・水位）が、すべて PDF の文字層に見つかった |
| text_partial | {s[check][text_partial]} | 見つからない数値が 1 つ以上ある |
| consistency_only | {s[check][consistency_only]} | 文字層と比べられない（C と、文字層を戻せなかった B）。辻褄の検査だけ |

- 文字層と比べた数値: {s[tv][0]} / {s[tv][1]} 個が見つかった。数値が文字層の「どこかに」あるかを見る検査で、正しい行の値かまでは確かめていない。打撃回数は 1 桁の数が多く、偶然見つかることがある。
- B の文字層は、埋め込まれた MS ゴシック・MS 明朝の字形の番号を、他の PDF の対応表で文字に戻して使った。
- 辻褄の検査（層の上端と下端がつながる、打撃回数の合計 = N 値、試験の深度が深くなっていく など）: {s[cv][0]} / {s[cv][1]} 件が合った。合わなかったものは consistency_issues に書いた。PDF 自体がそう書いてある場合も含む。
- low_confidence = true（{s[low]} 件）: 読み取りで自信が低い所、読めなかった所がある。中身は confidence と unreadable の欄。

## 欄の決まり

- 深度はすべて地表からの m。
- spt.depth_m は試験を始めた深度。50 回で打ち切った試験は n_value = 50、penetration_cm に実際の貫入量、note に表記（例 50/21）と換算 N。60 回で打ち切る様式もあり、その場合は note を見る。
- 自沈は n_value = 0、blows_10cm は空。10 cm ごとでない記録（1/30 など）も blows_10cm は空で、note に表記を書いた。
- total_depth_m は表題欄に印字された総掘進長（掘った穴の深さ）。layers_bottom_m は本体で土の種類が書いてある一番深い所（層の下端の最大）。ほとんどの地点で同じだが、{s[depth_diff]} 件で違う（PDF の中の食い違い）。ある深さの土を調べるときは layers_bottom_m を使う。最後の標準貫入試験は穴の底から先へ打ち込むので、総掘進長より深くまで届くことが多い。
- groundwater_m は地表からの深さ。測った日が複数あるときは groundwater_text に全部書き、数値は一番新しい日のもの（一部の地点は読み取り手が最初の値を入れた。groundwater_text を見る）。意味が分からない表記（-0.55 など）は空にした。
- elevation_m は書かれた値そのまま。elevation_is_local_benchmark = true は、現場で決めた仮の基準点（KBM など）からの高さで、標高（T.P.）ではない。
- 位置（lat, lon）: latlon_source が manual = 人が調べて入れた座標、sheet = 柱状図に書かれた緯度経度（測地系は書かれておらず未確定）、pdf_text = PDF の文字層の緯度経度、address_gsi = 調査位置の住所を国土地理院の住所検索で引いた町丁目の代表点（数百 m ずれうる）、空 = 位置不明。
  件数: sheet {s[loc][sheet]}・pdf_text {s[loc][pdf_text]}・address_gsi {s[loc][address_gsi]}・不明 {s[loc][none]}

## 出典・免責

- 元データ: 福岡市「福岡市 地質調査（ボーリング）調査データ」（https://data.bodik.jp/dataset/401307_boring_survey）、CC BY。このデータを使うときは出典として福岡市を表示する。
- このデータは AI による読み取りで、誤りを含みうる。元の PDF（source_url）で確かめてから使う。
- 正式な地盤調査の代わりにはならない。
