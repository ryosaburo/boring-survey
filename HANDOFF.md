# HANDOFF — boring-survey（福岡市ボーリング柱状図アプリ）
_更新: 2026-12-13_

## 今の状態
- ゴール：新技術で 1 円以上を稼ぐ。締め切り：なし
- 走っているもの：なし
- 返事待ち：なし
- できていること：446 件の取得、A/B/C の分類（A 244・B 105・C 97）、位置 241 件（PDF の緯度経度 174・住所検索 67）、KuniJiban の福岡市内 620 地点
- 読み取り：Claude Code（Opus 5.5）で 30 件（A 3・B 14・C 13）を画像から読んだ（data/derived/claude_extract/）。A の数値は文字層に全部あり、B は戻した文字層と比べて 1 件を除き全部あり（c7263bd9 は数字の字形が表になく比べられない）。辻褄の検査（層のつながり・打撃回数の合計=N値）は 30 件とも全部通った。今回の 20 件で 1 件あたり出力約 1 万・読み直し約 60 万トークン
- 次の一手：446 件の全部を読む途中。355 件は Opus 5.5、残りの A 91 件は Sonnet 5.5 で読む（data/derived/read_queue_opus.csv / read_queue_sonnet.csv）。読んだら check_extract.py と check_consistency.py、水位・KBM 標高・60 回打ち切りの書き方を揃える
- 場所：scripts/（取得〜ビューア）、data/derived/、data/artifacts/viewer/、docs/plan.md

## 落とし穴
- data/ は .gitignore。成果物はコミットされない
- PDF の緯度経度の測地系は PDF に書かれていない（未確定）
- 住所検索の点は町丁目の代表点で、数百 m ずれうる

## 記録
- 日ごとの記録は handoff/YYYY-MM-DD.md
