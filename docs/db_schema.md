# データの形（SQLite の表と、配る JSON）— 案

**SQLite の表の定義は `db/schema.sql` が正**（2026-12-19、全部の孔を入れる形にした）。下の「SQLite の表」は前の案。
作り方: `uv run python scripts/build_db.py` → `data/derived/boring.db`。手での修正は `db/corrections.csv` に足す
（列: borehole_id, table_name, kind, seq, column_name, new_value, reason, corrected_by, corrected_at）。

**座標の補完**（福岡市の孔）: 位置は `corrections.csv` ではなく `db/coords_manual.csv` に入れる（10 進の度、世界測地系）。
順番は `geocode_city.py` → `export_release.py`（候補が `data/derived/coords_todo.csv` に出る）→ 手入力 →
`export_release.py` → `check_datum.py` → `check_elev.py` → `build_dataset.py` → `build_db.py`。
学習の特徴（地形・地層）も、位置が変わった分は作り直す。

README の構成（PDF → Python のバッチ → SQLite → JSON/GeoJSON → Cloudflare Workers の静的な配信）に合わせた、表と書き出すファイルの案。
議論のたたき台で、決まったものではない。

## 全体の流れ

```
柱状図 PDF（福岡市 446 件）
  → 読み取り（scripts/ の各スクリプト。結果は data/derived/claude_extract/*.json）
  → 書き出し（scripts/export_release.py → boreholes.csv・layers.csv・spt.csv）
  → SQLite（下の表 1〜3）
  → 支持層の深さ・格子の推定（experiments/ のモデル。下の表 4〜6）
  → JSON/GeoJSON に書き出して Cloudflare Workers で配る
```

## SQLite の表

### 1. boreholes（孔。1 孔 1 行、福岡市 446 行）

`scripts/export_release.py` の `boreholes.csv` と同じ列。

| 列 | 中身 |
|---|---|
| id | 孔の ID（PDF の UUID の先頭 8 文字。実験の表では `city_` を付けて `city_01d3458d`） |
| source_title, source_url | 元の資料の名前と PDF の URL（BODIK） |
| fiscal_year, survey_period | 年度、調査の期間（書いてあるまま） |
| survey_name, boring_name | 工事名、孔の名前（No.2 など） |
| location_text | 柱状図に書かれた場所 |
| lat, lon, latlon_source | 緯度経度と、その出どころ（柱状図に書いてあった / 住所から求めた） |
| client, contractor | 発注者、調査会社 |
| elevation_m, elevation_text, elevation_is_local_benchmark | 孔口の標高、書いてある文字、仮の基準点からの標高か |
| total_depth_m, layers_bottom_m | 掘った深さ、一番下の層の下端 |
| groundwater_m, groundwater_text | 地下水位 |
| pdf_class, read_by, check, low_confidence | PDF の系統（A・B・C）、読み取ったモデル、文字層との突き合わせの結果、読み手が確信の低いところがあったか |
| n_layers, n_spt | 層の数、標準貫入試験の数 |

### 2. layers（土層。3,635 行）

| 列 | 中身 |
|---|---|
| id | boreholes.id |
| top_m, bottom_m | 層の上端・下端の深さ（m） |
| soil, color, note | 土質の名前（盛土・シルト・頁岩など）、色、記事 |

### 3. spt（標準貫入試験。7,377 行）

| 列 | 中身 |
|---|---|
| id | boreholes.id |
| depth_m | 試験の深さ（m） |
| blows_10cm_1〜3 | 10 cm ごとの打撃回数 |
| n_value, penetration_cm | N 値、貫入量 |
| note | 書いてあるまま |

### 4. support_layer（孔ごとの支持層の深さ。1〜3 から計算）

| 列 | 中身 |
|---|---|
| id | boreholes.id |
| definition | 定義の名前（今は「N 値 50 以上が下 3 m も続く最初の深さ」） |
| depth_m, reached | 支持層の深さ、そこまで掘っているか（掘っていなければ depth_m は空） |
| max_spt_m | 一番深い試験の深さ |
| soft_below | 支持層の下に N 値の低い層があるか |

### 5. grid_predictions（格子の点ごとの推定。孔の無い場所に出す値）

| 列 | 中身 |
|---|---|
| cell_id | 格子の番号（緯度経度から計算で決まる） |
| lat, lon, ward | 格子の点の位置、区 |
| pred_m | 推定の支持層の深さ |
| lo_m, hi_m | 80% 区間の下限・上限 |
| dmin_km | 一番近い孔までの距離（遠いほど外れやすいので画面に出す） |
| model_version | model_versions.model_version |

### 6. model_versions

| 列 | 中身 |
|---|---|
| model_version | 版の名前 |
| created_at | 作った日 |
| description | モデルの作りと、学習に使った孔の数 |
| cv_mae_m, test_mae_m, coverage80 | 交差検証とテスト用の地点での平均の誤差、80% 区間に入った割合 |

## 液状化の判定（発展の機能）に要る列

道路橋示方書の FL・PL の計算に要るのは、N 値（spt.n_value）、土質（layers.soil）、地下水位（boreholes.groundwater_m）。
細粒分含有率は柱状図にほとんど書かれていないので、土質の名前から仮に決めることになる（その仮定を画面に書く）。

## 配るファイル（JSON/GeoJSON）

| ファイル | 中身 | 大きさの見込み |
|---|---|---|
| `points.geojson` | 孔 1 つ 1 点。ID、名前、調査年、表層の土質、支持層の深さ、PDF の URL | 数百 KB |
| `boreholes/<id>.json` | 孔ごとの土層と標準貫入試験（地点を選んだときに読む） | 1 つ数 KB |
| `grid.json` | 格子の推定（表 5）。今は 250 m 間隔の 5,340 点（`release/grid.json`）。100 m 間隔なら約 3 万点 | 250 m で約 260 KB。100 m なら 1〜2 MB の見込み |

格子の推定は、最初は 1 つのファイルで試す。読み込みが重ければ、地図のタイル（z/x/y）ごとのファイルに分ける。

## 推定のモデルと、推論に要るもの

モデルの作りは、説明のページ（experiments/reports/model_pair/）を参照。モデルは近くの孔の深さに差を足して推定するので、
推論には学習に使った孔の表（位置・支持層の深さ・地形と地層の特徴）、地図のデータ（5 m 標高・地形分類）、産総研の孔の一覧、
学習済みのモデルが要る。これらは Python のバッチの側に置き、Cloudflare には表 5 の書き出し（grid.json）だけを置く。

いまの状態（2026-12-19）: テスト用の 138 地点での答え合わせ（平均の誤差 3.94 m、80% 区間に入った割合 79.7%）の後、全部の孔で学習し直したモデルと、250 m の格子の推定を `release/` に置いた（`release/README.md`）。

## 出典の表示（書き出すファイルと画面の両方に）

- 福岡市 地質調査（ボーリング）調査データ（CC BY）
- KuniJiban の孔を使う場合：「国土地盤情報検索サイト（KuniJiban）の地盤情報」であることを表示する（利用規約 第 4 条）
- 国土地理院（5 m 標高、地形分類）、産総研 地質調査総合センター（海陸シームレス地質情報集「福岡沿岸域」（2013）のボーリングデータ一覧）
- 免責：参考の値で、正式な地盤調査の代わりにはならない
