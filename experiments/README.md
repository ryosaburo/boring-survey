# 実験の置き場と決まり

支持層の深さ（N 値 50 以上が初めて出た深度）を推定する実験を、番号で管理する。台帳は `LEDGER.md`、計画は `PLAN.md`。

## ディレクトリ

```text
experiments/
  README.md          … この決まり
  LEDGER.md          … 台帳。1 行 = 1 実験（番号・日付・問い・変えたこと・主な結果・判定）
  PLAN.md            … 実験計画（2026-12-13 作成。番号は計画の番号で、台帳の番号と同じとは限らない）
  lib/               … すべての実験で共通のコード
    common.py        … 地点の読み込み、交差検証の分け方（spatial・spatial_point・random・ward）、距離の帯、成績
    runner.py        … 交差検証を回し、推定と成績と記録を書く
    record.py        … run.json（コマンド・コミット・版・入力のハッシュ）を書く
    baselines.py     … 中央値・最寄り・距離の重み付き平均・クリギング
    gbm.py           … LightGBM（近くの地点の特徴、パラメータの選び方、標高で学ぶ形）
    compare.py       … いくつかの run を同じ地点・同じ組・同じ帯でそろえて比べる
    same_preds.py    … 古い推定と新しい推定が同じかを確かめる
  features/          … 特徴を作るスクリプト（出力は data/derived/）
  E00_dataset/ …     … 実験ごとのディレクトリ（E + 2 桁の番号 + 短い名前）
    README.md        … 問い・条件・コマンド・結果・判定・次にすること
    run.py           … その実験の run を回す（--only で選ぶ）
    results/<run>/   … run.json と results.json（コミットする）
    results/compare_*.json … 比べた結果（コミットする）
  reports/           … 外に見せるページの元（Markdown）と、ページを作るスクリプト
```

地点ごとの推定は `data/exp/<番号>/<run>/preds.csv` に置く（大きいのでコミットしない。`run.py` を回せば作り直せる）。

## 番号の付け方

- 番号は始めた順に付ける（E00、E01、…）。使った番号は取り消さず、やめた実験も台帳に「やめた」と理由を書いて残す。
- 1 つの実験の中の条件の違いは run の名前で分ける（例：`kriging_city`、`kriging_all`）。
- 前の実験の run を基準にするときは `E01/kriging_city` のように書く。

## 1 つの実験の手順

1. `LEDGER.md` に行を足し、問いと変えることを書く（結果の欄は空のまま）。
2. `EXX_名前/run.py` を書き、`uv run python experiments/EXX_名前/run.py` で回す。
   - 分け方は少なくとも `spatial`（主の指標）。足したデータの効果を見る実験では `ward`（区ごと）も回す。
   - `results.json` のリークの数で `same_project` が 0 であることを確かめる。
3. `uv run python experiments/lib/compare.py --split spatial --ref <基準> --runs <run …> --out experiments/EXX_名前/results/compare_spatial.json` で基準とそろえて比べる。
4. `README.md` に結果と判定を書き、`LEDGER.md` の行を埋める。
   - 採用の条件は `PLAN.md` の通り：場所で分けた MAE が、5 回のばらつき（標準偏差）より大きく下がり、5 回のうちほとんどで下がったときだけ採用する。
5. コミットする（`run.json` にコミットの番号が入るので、回す前にコードをコミットしておくとよい）。

## 基準にする run

- 地図のデータを使わない基準：`E01/kriging_city`（クリギング、福岡市内だけで学習）。
- その時点で一番よい方法：`LEDGER.md` の「今のいちばん」の行。
