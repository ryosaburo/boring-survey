# E09：産総研の 20 万分の 1 日本シームレス地質図 V2 を足す

- 日付：2026-12-14
- 問い：地表の地質（地層の時代・岩相）を足すと、誤差が下がるか。
- データ：日本シームレス地質図 V2 の凡例 API（`https://gbank.gsj.jp/seamless/v2/api/1.2/legend.json?point=<緯度>,<経度>`）。1,730 地点を 0.2 秒あけて引いた（`experiments/features/seamless.py`、`data/derived/seamless_cache.json`）。
- 利用条件：政府標準利用規約（第 2.0 版）準拠。出典を書けば改変を含めて二次利用できる（https://gbank.gsj.jp/seamless/agreement.html）。
- 特徴：時代（完新世 909 地点、白亜紀 551、後期更新世 122、古第三紀 81、ほか 67）と岩相（谷底平野・山間盆地・河川・海岸平野堆積物 763、花崗閃緑岩 352、花崗岩 197、盛り土・埋立地・干拓地 100 など）のワンホット。凡例の無い地点 59（海の上など）。
- コマンド：`uv run python experiments/E09_seamless/run.py`

## run

`seamless_terrain_all`（E03 の特徴＋地質）、`seamless_gsj20_all`（E05 の特徴＋地質）。

## 結果（MAE、m。`results/compare_spatial_vs_E03.json`、`../E07_jshis/results/compare_spatial_vs_E05.json`）

| run | spatial 全体 | 足す前との差（平均 ± 標準偏差、下がった回数） | 1 km より遠い | ward |
|---|---|---|---|---|
| seamless_terrain_all（E03 と比べる） | 4.58 | +0.01 ± 0.06（2/5） | 4.88 | 5.21 |
| seamless_gsj20_all（E05 と比べる） | 4.41 | −0.03 ± 0.03（1/5） | 4.72 | 4.89 |

## 判定

- **採用しない。** 20 万分の 1 の地質図は、福岡市の平野の大半を「谷底平野・海岸平野堆積物」の 1 つの区分にしていて、平野の中の違いを持たない。山地と平野の区別は地形（E03）がすでに持っている。
