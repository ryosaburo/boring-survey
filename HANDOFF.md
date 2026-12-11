# HANDOFF — boring-survey（福岡市ボーリング柱状図アプリ）
_更新: 2026-12-11_

## 今の状態
- ゴール：新技術で 1 円以上を稼ぐ。締め切り：なし
- 走っているもの：なし
- 返事待ち：なし
- できていること：446 件の取得、A/B/C の分類（A 244・B 105・C 97）、位置 241 件（PDF の緯度経度 174・住所検索 67）、KuniJiban の福岡市内 620 地点
- 読み取り：Claude Code が画像から 10 件を読んだ（data/derived/claude_extract/）。A の 3 件は数値 132 個がすべて PDF の文字の中に見つかった（位置までは見ていない）。B・C の精度は未測定
- 次の一手：B・C を Claude Code で読み、正解と比べて精度を数える（plan.md の Step 2）
- 場所：scripts/（取得〜ビューア）、data/derived/、data/artifacts/viewer/、docs/plan.md

## 落とし穴
- data/ は .gitignore。成果物はコミットされない
- PDF の緯度経度の測地系は PDF に書かれていない（未確定）
- 住所検索の点は町丁目の代表点で、数百 m ずれうる

## 記録
- 日ごとの記録は handoff/YYYY-MM-DD.md
