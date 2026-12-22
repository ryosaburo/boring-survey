# 福岡市 地質調査（ボーリング）データ活用アプリ

福岡市がオープンデータとして公開しているボーリング調査データ（柱状図PDF）を構造化し、**住所を入れると近くの地盤情報がすぐ分かる**アプリを作るプロジェクトです。

## 何を解決するか

- 柱状図は大量のPDFとして公開されており、工事名のファイル名から1枚ずつ開いて探すしかない
- 地盤調査は高価なため、土地を買う・建てる前の段階で「この辺は地盤が固そうか、柔らかそうか」の当たりをつけたい
- 正式な地盤調査の代わりにはならない。**お金をかける前の事前検討**の道具として使う

想定ユーザーは、地元の工務店・設計事務所、不動産会社、土地を買って家を建てる個人などです。

## データ

- 元データ: 福岡市「福岡市 地質調査（ボーリング）調査データ」（[data.bodik.jp](https://data.bodik.jp/dataset/401307_boring_survey)）
- 約446件のPDF（1ボーリング＝1PDF）
- ライセンス: CC BY（出典表記が必要）
- PDFは次の3系統が混在している
  - A: 文字層が正常 → 文字層から直接抽出
  - B: 文字層が文字化け → 画像化してOCRなど
  - C: スキャン画像（古い手書き様式など） → 画像認識AIなどを検討

## 主な機能（MVP）

- 地図に調査地点を表示
- 住所検索で、近い順に調査結果を表示
- 地点ごとの柱状図の要約（表層の土質、支持層までの深さの目安）と、元PDFへのリンク
- 調査年・出典・免責の表示

発展として、地点ごとの簡易な液状化判定（参考表示）と、既存のハザード情報との比較検証を予定しています。

## 技術構成

- 処理（バッチ）: Python（PDFの分類・抽出・検証・液状化判定）、結果はSQLiteに保存
- フロント: React + Vite、地図は MapLibre GL（またはLeaflet）
- 配信: Cloudflare Workers（静的アセット）。処理結果はJSON（GeoJSON）に書き出して配信する

```
PDF → [Python バッチ] → SQLite → JSON/GeoJSON → [React on Cloudflare Workers]
```

## 進め方

開発期間は約1か月、チームは4人＋メンターです。大まかな流れは次のとおりです。

1. データを取得する
2. PDFを3系統に分類する
3. 系統ごとに抽出方法を検証し、精度を測る
4. データの形を決め、全件を処理して精度チェックする
5. 地図＋住所検索のMVPを作る
6. 想定ユーザーに見せて、表示する情報を絞る
7. 余力があれば、液状化の簡易判定を足す

詳細な計画は、企画まとめのドキュメント（[docs/plan.md](docs/plan.md)）を参照してください。

## 注意事項

- このアプリの情報は**参考データ**であり、正式な地盤調査の代替ではありません
- 柱状図は調査時点の記録で、古いものは数十年前の調査です。現在の地盤状況を示すものではありません
- 液状化の判定は簡易な試算で、仮定を置いています。実際の危険度を保証するものではありません

## フロントエンドのセットアップ

フロントエンドは React + Vite で構成し、Cloudflare Workers Static Assets から配信します。
チーム開発では Node.js 24 LTS を使用してください。`.nvmrc` に記載した `24.24.0` を標準バージョンとし、Node.js 24 系の更新版も利用できます。

```sh
npm ci
npm run dev
```

本番用ファイルの生成とWorkersへのデプロイ:

```sh
npm run build
npm run deploy
```

`wrangler.jsonc` は Vite の出力先 `dist/` を静的アセットとして配信し、SPA のルートアクセスを有効にします。デプロイにはCloudflareアカウントへの認証が必要です。

## セットアップ

Python の環境は uv で作る（Python 3.12。使うライブラリは `pyproject.toml`、版は `uv.lock` に固定）。

```sh
uv sync                                    # 環境を作る（.venv/）
uv run python scripts/build_dataset.py     # E00：学習用の表
uv run python experiments/E01_baselines/run.py   # E01：基準の方法
```

推定の実験は `experiments/` に番号（E00、E01、…）で置く。決まりは `experiments/README.md`、台帳は `experiments/LEDGER.md`。

## データベースと座標の補完（使う順番）

`data/` があるパソコンで、上から順に実行する。`data/derived/base_fukuoka.geojson`（区の境界）も要る。

```sh
uv run python scripts/classify.py                      # 1. PDF を分類し、文字層の座標・住所を取る
#   2. 柱状図の読み取り（済んでいれば飛ばす）
uv run python scripts/check_extract.py                 # 3. 読み取りの確認
uv run python scripts/check_consistency.py
uv run python scripts/geocode_city.py                  # 4. 住所から座標を補う（読み取りの後に回す）
uv run python scripts/export_release.py                # 5. 手入力の候補が data/derived/coords_todo.csv に出る
#   6. 候補の柱状図を見て、db/coords_manual.csv に緯度経度（10 進、世界測地系）と調べ方を書く
uv run python scripts/export_release.py                # 7. 手入力を反映
uv run python scripts/check_datum.py                   # 8. 測地系の確認
uv run python scripts/check_elev.py                    # 9. 5 m 標高との突き合わせ
uv run python scripts/build_dataset.py                 # 10. 学習用の表
uv run python experiments/features/fetch_gsi_tiles.py  # 11. 地形の特徴と、広い範囲の KuniJiban の表
uv run python experiments/features/terrain.py
uv run python experiments/features/build_wide.py
uv run python scripts/build_db.py                      # 12. data/derived/boring.db
```

- 手入力の対象は福岡市の孔。`db/coords_manual.csv` の座標は、ほかのどの座標よりも優先する。
- 位置が変わった孔は地層の特徴も変わるので、学習の前に `experiments/features/` の地層の特徴も作り直す。
- DB の値の修正は `db/corrections.csv`（DB にだけ反映される）。

## 出典・ライセンス

- データ: 福岡市（CC BY）
- コードのライセンスは、チームで決めて追記します
