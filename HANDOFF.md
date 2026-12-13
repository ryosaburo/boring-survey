# HANDOFF — boring-survey（福岡市ボーリング柱状図アプリ）
_更新: 2026-12-13_

## 今の状態
- ゴール：新技術で 1 円以上を稼ぐ。締め切り：なし
- 走っているもの：なし
- 返事待ち：なし
- できていること：446 件の取得、A/B/C の分類（A 244・B 105・C 97）、位置 241 件（PDF の緯度経度 174・住所検索 67）、KuniJiban の福岡市内 620 地点
- 読み取り：446 件すべて Opus 5.5 で読んだ（Sonnet で読んだ 91 件は Opus で読み直して置き換え、控えは data/derived/claude_extract_sonnet/）。文字層と比べられた 338 件で数値 22,641 個中 22,635 個が文字層にあった。C 97 件と戻せない B 11 件は辻褄の検査だけ
- 次の一手：ユーザーが zip（data/artifacts/福岡市地質データ_20261213.zip、scripts/export_release.py で作る）を Slack で共有。その後、C の数枚を人が見て正解を作る／地図ビューアを全件で作り直す
- 場所：scripts/（取得〜ビューア）、data/derived/、data/artifacts/viewer/、docs/plan.md

## 落とし穴
- data/ は .gitignore。成果物はコミットされない
- PDF の緯度経度の測地系は PDF に書かれていない（未確定）
- 住所検索の点は町丁目の代表点で、数百 m ずれうる

## 記録
- 日ごとの記録は handoff/YYYY-MM-DD.md
