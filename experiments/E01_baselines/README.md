# E01：地図のデータを使わない基準の方法

- 日付：2026-12-13（はじめの版 c107375、分け方のリークを直した版 0d8302d、2026-12-14 に `experiments/` の共通コードで回し直した）
- 問い：近くの柱状図の値だけで、支持層の深さをどれくらいの誤差で推定できるか。のちの実験の基準を決める。
- コマンド：`uv run python experiments/E01_baselines/run.py`（8 run、約 5 分）
- 方法の定義：`experiments/lib/baselines.py`。評価の定義：`experiments/lib/common.py`。

## run

| run | 方法 | 学習に使う地点 |
|---|---|---|
| `median_city` / `median_all` | 学習の地点の中央値 | 福岡市内だけ / 周りの市町も |
| `nearest_city` / `nearest_all` | 一番近い学習の地点の値 | 同上 |
| `idw_city` / `idw_all` | 距離の重み付き平均（k と p は 1 工事ずつ抜いて選ぶ） | 同上 |
| `kriging_city` / `kriging_all` | 通常クリギング（指数型のバリオグラム） | 同上 |

分け方は 4 通り（spatial・spatial_point・random・ward）。

## 回し直しの確かめ

前のコード（`scripts/exp1_baselines.py`、コミット 7733504）の推定（`data/derived/exp1_preds.csv`、`exp1_citytrain_preds.csv`）と、
新しいコードの推定を (分け方, 回, 地点) でそろえて比べ、8 run のすべてで 11,505 件の推定・区間の差の最大が 0 であった
（`results/reproduce_check.jsonl`、`experiments/lib/same_preds.py`）。ward の分け方は新しく足した。

## 結果（MAE、m。5 回の平均 ± 標準偏差。ward は 1 回）

帯は「学習の福岡市内の地点からの距離」で決めた（2026-12-14 から。前の記録の帯は学習のすべての地点からの距離で、
`*_all` の帯ごとの値は前の記録と違う）。

| run | spatial | spatial の 1 km より遠い帯 | ward | random | 80% 区間に入った割合（spatial） |
|---|---|---|---|---|---|
| median_city | 6.46 ± 0.07 | 6.88 | 6.59 | 6.38 | 0.80 |
| nearest_city | 5.88 ± 0.29 | 5.79 | 6.23 | 4.16 | 0.76 |
| idw_city | 5.05 ± 0.10 | 5.89 | 5.32 | 3.63 | 0.76 |
| **kriging_city** | **5.04 ± 0.12** | **6.13** | 5.72 | 3.76 | 0.82 |
| median_all | 6.46 ± 0.03 | 6.68 | 6.50 | 6.42 | 0.75 |
| idw_all | 5.11 ± 0.16 | 6.08 | 5.43 | 3.64 | 0.70 |
| kriging_all | 4.78 ± 0.12 | 5.38 | 5.27 | 3.66 | 0.74 |

リークの数（`results/<run>/results.json`）：spatial と ward で同じ工事の孔が学習の側にある答え合わせの地点は 0。
spatial_point は 1,950〜2,003 件、random は 3,418〜3,428 件（3,835 件中）。

## 判定

- 基準は `E01/kriging_city`（spatial 5.04 m、1 km より遠い帯 6.13 m）。
- 周りの市町を学習に足すと、クリギングは spatial で 0.26 m、ward で 0.45 m 下がった。区間は 0.82 から 0.74 に狭くなった。
- ランダムな分け方は、同じ工事の孔が学習の側にあるため MAE が 1.3 m ほど小さく出る。比べるためだけに残す。

これまでの詳しい書き物：`experiments/reports/exp1_results.md`（ページ https://claude.ai/artifact/MGYU1hKMMyJokmdJzDAVAR）。
