# HANDOFF — boring-survey（福岡市ボーリング柱状図アプリ）
_更新: 2026-12-14_

## 今の状態
- ゴール：新技術で 1 円以上を稼ぐ。締め切り：なし
- 走っているもの：なし
- 返事待ち：市場の調べ（~/research/ground-info-market/digest.html）が感覚と合ったか、ユーザーの答え
- 推定の実験は `experiments/` に番号で置く（決まり `experiments/README.md`、台帳 `experiments/LEDGER.md`、ページ https://claude.ai/artifact/SFqujzLvdRPiC1EjvcwgxX）
- 今のいちばん：`E08/conflog_spatial`（近くの地点＋地形＋産総研の層の境目の深さの LightGBM）。場所と工事で分けた MAE 4.38 m（基準のクリギング 5.04 m）、1 km より遠い土地 4.58 m、80% 区間 0.795
- 採用しなかったもの：標高で学ぶ（E06）、J-SHIS（E07、販売には問い合わせが要る）、シームレス地質図（E09）、残差のクリギング（E10）
- 推定の地図（250 m 格子）：https://claude.ai/artifact/8pTcYA8hM3iPgSxwweBENZ（`experiments/reports/make_map_page.py`）。使う人の目線の精度は `experiments/reports/accuracy_summary.json`
- 次の一手：売れる所があるかの判断（無料の地盤サポートマップを開いて比べる、業界の人に地図を見せる）。精度の改善は台帳の「次の候補」（近い帯の区間、外した 98 地点を確かめて戻す、九州全体の KuniJiban、届かなかった地点の使い方）
- データの取得と読み取り（446 件の PDF、位置、KuniJiban）は `scripts/`、学習用の表は E00（`scripts/build_dataset.py`）

## 落とし穴
- data/ は .gitignore。成果物はコミットされない
- PDF の緯度経度の測地系は PDF に書かれていない（未確定）
- 住所検索の点は町丁目の代表点で、数百 m ずれうる

## 記録
- 日ごとの記録は handoff/YYYY-MM-DD.md
