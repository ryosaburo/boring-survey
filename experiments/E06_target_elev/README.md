# E06：支持層の「標高」を学ぶ

- 日付：2026-12-14
- 問い：支持層の面は、深さよりも標高（孔口標高 − 深さ）のほうがなめらかにつながるのではないか。標高を学んで深さに戻すと誤差が下がるか。
- 作り方：`experiments/lib/gbm.py` の `target="elev"`。近くの地点の特徴も標高で作る。推定の標高を、答え合わせの地点の孔口標高から引いて深さに戻す。
- コマンド：`uv run python experiments/E06_target_elev/run.py`

## run

| run | 方法 | 比べる相手 |
|---|---|---|
| `elev_kriging_all` | クリギングで標高を補間 | E01/kriging_all |
| `elev_terrain_all` | LightGBM（E03 と同じ特徴）で標高を学ぶ | E03/terrain_all |
| `elev_gsj20_all` | LightGBM（E05 と同じ特徴）で標高を学ぶ | E05/gsj20_all |

## 結果（`../E05_gsj_strata/results/compare_spatial_vs_E03.json`。MAE、m）

| run | spatial 全体 | 1 km より遠い | ward | 深さで学んだ同じ方法 |
|---|---|---|---|---|
| elev_kriging_all | 8.57 | 17.51 | 14.89 | 4.78（E01/kriging_all） |
| elev_terrain_all | 5.63 | 7.80 | 5.62 | 4.59（E03/terrain_all） |
| elev_gsj20_all | 5.32 | 7.06 | 5.35 | 4.38（E05/gsj20_all） |

## 判定

- **やめる。** どの方法でも深さで学ぶより上がり、5 回のすべてで上がった。1 km より遠い帯で大きく上がった（クリギングで 17.5 m）。
- 遠い所では、近くの地点と答え合わせの地点の地表の高さが違う（丘陵と低地など）。支持層の標高を近くから借りると、地表の高さの差がそのまま深さの誤差になる。深さで学ぶほうが、地表の起伏に沿った支持層の形に合っている。
