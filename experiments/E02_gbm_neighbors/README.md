# E02：LightGBM（位置と近くの地点の値だけ）

- 日付：2026-12-13（はじめの版 49de10a、2026-12-14 に共通コードで回し直した）
- 問い：近くの地点の値から作った特徴で、LightGBM はクリギングを下回るか。
- コマンド：`uv run python experiments/E02_gbm_neighbors/run.py`（1 run 約 7 分、5 本同時に回したとき）
- 特徴とパラメータの選び方：`experiments/lib/gbm.py` の先頭。近くの地点の特徴は、その回の学習の組の地点だけから作り、学習の行では自分と同じ工事の地点を除く。

## run

`base_city`（福岡市内だけで学習）、`base_all`（周りの市町も）。分け方は spatial と ward（random は 2026-12-14 から回さない。前の記録にはある）。

## 回し直しの確かめ

前の推定（`data/derived/exp2_base[_citytrain]_preds.csv`）と spatial の 3,835 件で差の最大が 0（`results/reproduce_check.jsonl`）。

## 結果（`../E03_terrain/results/compare_spatial.json`、`../E04_ward_split/results/compare_ward.json`）

| run | spatial 全体 | spatial 1 km より遠い | 基準との差（全体、下がった回数） | ward | 80% 区間に入った割合 |
|---|---|---|---|---|---|
| E01/kriging_city（基準） | 5.04 | 6.13 | — | 5.72 | 0.82 |
| base_city | 4.79 | 5.55 | +0.24（5/5） | 5.85 | 0.67 |
| base_all | 4.76 | 5.52 | +0.27（4/5） | 5.62 | 0.67 |

- 選ばれたパラメータ（base_all、25 回）：(7, 150, l1) が 15 回。重要度の上位は近い 16 地点の重み付き平均 31%、近い 5 地点の平均 23%。

## 判定

- spatial ではクリギングより 0.24〜0.27 m 下がったが、周りを足したクリギング（E01/kriging_all、4.78 m）との差は 0.02 m で、ward では base_city がクリギングより 0.13 m 上がった。近くの地点だけでは、クリギングとの差ははっきりしない。
- 80% 区間は 67% で狭い（E08 で直す）。
