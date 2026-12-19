# E07：J-SHIS の表層地盤（AVS30・増幅率・微地形区分）を足す

- 日付：2026-12-14
- 問い：防災科研 J-SHIS の 250 m メッシュの表層地盤の値を足すと、誤差が下がるか。
- データ：J-SHIS 表層地盤 V4（`https://www.j-shis.bosai.go.jp/map/api/sstrct/V4/meshinfo.geojson`）。地点の入る 250 m メッシュの AVS30、増幅率、微地形区分（JCODE）。485 メッシュを 0.2 秒あけて引いた（`experiments/features/jshis.py`、`data/derived/jshis_cache.json`）。
- 利用条件：J-SHIS 利用規約（https://www.j-shis.bosai.go.jp/agreement）。加工した成果物は頒布できるが、**販売を予定する場合は問い合わせが要る**（第 5 条）。売り物に使うなら、先に問い合わせる。
- 注意：J-SHIS の表層地盤モデルは既存のボーリングも使って作られているので、答え合わせの孔の情報が間接に入っている可能性がある（公開の製品で、使う場面でも同じ値が手に入る）。
- コマンド：`uv run python experiments/E07_jshis/run.py`

## run

`jshis_terrain_all`（E03 の特徴＋J-SHIS）、`jshis_gsj20_all`（E05 の特徴＋J-SHIS）。

## 結果（`results/compare_spatial_vs_E05.json`、`../E05_gsj_strata/results/compare_spatial_vs_E03.json`。MAE、m）

| run | spatial 全体 | 足す前との差（平均 ± 標準偏差、下がった回数） | 1 km より遠い | ward |
|---|---|---|---|---|
| jshis_terrain_all（E03 と比べる） | 4.60 | −0.01 ± 0.03（2/5） | 4.88 | 5.18 |
| jshis_gsj20_all（E05 と比べる） | 4.35 | +0.03 ± 0.05（3/5） | 4.64 | 4.84 |

微地形区分の地点の数（`jshis.py` の出力）：丘陵 497、扇状地 239、後背湿地 221、砂礫質台地 207、谷底低地 171、埋立地 109、三角州・海岸低地 109 など。

## 判定

- **採用しない。** 下がった量が 5 回のばらつきより小さく、5 回のうち 2〜3 回しか下がらなかった。地形分類（E03）と同じ情報を 250 m の粗さで持っているだけとみられる。
