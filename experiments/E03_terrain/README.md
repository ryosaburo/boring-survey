# E03：LightGBM に地形を足す

- 日付：2026-12-13（はじめの版 49de10a、2026-12-14 に共通コードで回し直した）
- 問い：国土地理院の地形分類と 5 m 標高から作った特徴を足すと、特に調査地点から遠い土地で誤差が下がるか。
- 特徴の作り方：`experiments/features/fetch_gsi_tiles.py`（タイルを取る）→ `experiments/features/terrain.py`（`data/derived/terrain_features.csv`）。地形の特徴は位置と地図だけから作り、支持層の深さを使わない。
- コマンド：`uv run python experiments/E03_terrain/run.py`（1 run 約 9 分）

## run

`terrain_city`、`terrain_all`。分け方は spatial と ward。

## 回し直しの確かめ

前の推定（`data/derived/exp2_terrain[_citytrain]_preds.csv`）と spatial の 3,835 件で差の最大が 0（`results/reproduce_check.jsonl`）。

## 結果（`results/compare_spatial.json`、MAE、m、5 回の平均）

| run | 全体 | 0〜250 m | 250〜500 m | 500 m〜1 km | 1 km より遠い | 面積で重み付け | 80% 区間 |
|---|---|---|---|---|---|---|---|
| E01/median_city | 6.46 | 6.54 | 6.68 | 5.84 | 6.88 | 6.50 | 0.82 |
| E01/kriging_city（基準） | 5.04 | 5.26 | 4.50 | 4.29 | 6.13 | 5.21 | 0.82 |
| E01/kriging_all | 4.78 | 5.23 | 4.31 | 4.07 | 5.38 | 4.80 | 0.74 |
| E02/base_all | 4.76 | 5.01 | 4.19 | 4.30 | 5.52 | 4.87 | 0.67 |
| terrain_city | 4.61 | 5.22 | 4.24 | 3.94 | 4.84 | 4.52 | 0.63 |
| terrain_all | 4.59 | 5.10 | 4.23 | 4.00 | 4.84 | 4.52 | 0.66 |

基準との差：terrain_all は全体で +0.45 m（5/5）、1 km より遠い帯で +1.29 m（5/5）。答え合わせの数（5 回の平均）は帯の順に 240、155、170、144。

## 判定

- 採用。1 km より遠い帯で、基準より 1.29 m、地形なし（E02/base_all）より 0.68 m 下がった。
- 重要度の上位：近い 16 地点の重み付き平均 24%、近い 5 地点の平均 16%、1 km 以内の水面の割合 6%。
- 区ごとに分けると（E04）、差は小さくなる。

これまでの詳しい書き物：`experiments/reports/exp2_3_results.md`（ページ https://claude.ai/artifact/4aFQAK574RRZ135pvu8DKi）。
