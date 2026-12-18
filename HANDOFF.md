# HANDOFF — boring-survey（福岡市ボーリング柱状図アプリ）
_更新: 2026-12-17_

## 今の状態
- ゴール：新技術で 1 円以上を稼ぐ。締め切り：なし
- 走っているもの：なし（2026-12-15 10:53 にセッションが落ち、実験は止まった。広い範囲の KuniJiban の XML 7,834 地点は取り終えた。学習の表 `sites_wide.csv` は 1,900 地点分まで。残りは `experiments/features/build_wide.py` を回す）
- 返事待ち：(1) 支持層の定義を「N 値 50 が下 3 m 続く」に変えるか（E14） (2) テスト用の地点で確かめる時期 (3) 市場の調べ（~/research/ground-info-market/digest.html）が感覚と合ったか
- 第 2 期（精度を上げる実験）：計画 `experiments/PLAN2.md`、台帳 `experiments/LEDGER.md`、まとめのページ https://claude.ai/artifact/GBvwuZKEKwejk3qxNXKMWW（`experiments/reports/make_phase2_page.py`）
- テスト用の地点 138（`experiments/lib/holdout_sites.csv`）は取り分けたまま未使用。`common.load()` は dev だけを返す。テストは `BS_TEST=1` で期の終わりに 1 回だけ（`TEST_LOG.md`）
- いまのいちばん（2026-12-19）：テスト 138 地点で E38/avg3_xp 3.94 m・区間 0.797 が、ペアのモデル（E42 4.04・E47 4.08、区間 0.67〜0.69）を下回った（差の 95% 区間は 0 を含む）。共有物は E38/avg3_xp のまま。ペアのモデルの交差検証の差がテストで出なかった理由を調べる
- 注意：産総研の層の特徴に、答え合わせの地点と同じ工事の孔が入っていた（E32）。これからの比べとテストは同じ工事の孔を除いた特徴（`gsj_features_r20_xp.csv`・`_hdep_xp.csv`、`features/gsj_xp.py`）で行う
- 推定の地図（250 m 格子、第 1 期のモデル）：https://claude.ai/artifact/8pTcYA8hM3iPgSxwweBENZ。作り直すときは `load("all")` で（`predict_map.py` は今 dev だけを読む）
- 次の一手：ユーザーの返事を受けて、テスト用の地点で 3 つ（クリギング、第 1 期のいちばん、いまのいちばん）を 1 回確かめる。誤差が残るのは 20 m より深い地点（MAE 8.0 m、7.7 m 浅く推定）
- データの取得と読み取り（446 件の PDF、位置、KuniJiban）は `scripts/`、学習用の表は E00（`scripts/build_dataset.py`）

## 落とし穴
- data/ は .gitignore。成果物はコミットされない
- PDF の緯度経度の測地系は PDF に書かれていない（未確定）
- 住所検索の点は町丁目の代表点で、数百 m ずれうる

## 記録
- 日ごとの記録は handoff/YYYY-MM-DD.md
