# E00：学習用の表を作る（データをそろえる）

- 日付：2026-12-13（コミット c2baed0、周りの市町を足したのは 49de10a）
- 問い：福岡市の柱状図と KuniJiban を、1 地点 1 行の同じ形の表にできるか。位置と標高は正しいか。

## したこと

| 手順 | スクリプト | 出力 |
|---|---|---|
| KuniJiban を取る（福岡市内と周りの市町） | `scripts/download_kunijiban.py [--around]` | `data/kunijiban/` |
| 測地系を確かめる（住所の逆引き） | `scripts/check_datum.py` | `data/derived/datum_check.json` |
| 孔口標高を国土地理院の DEM と比べる | `scripts/check_elev.py` | `data/derived/elev_check.json` |
| 学習用の表を作る | `scripts/build_dataset.py` | `data/derived/sites.csv`、`kuni_spt.csv`、`kuni_layers.csv`、`dataset_summary.json` |

定義（支持層の深さ、同じ工事の鍵、同じ調査のまとめ方、外す条件）は `results/dataset_summary.json` の「定義」と `scripts/build_dataset.py` の先頭にある。

## 結果（`results/dataset_summary.json`）

- 地点 1,807 のうち、学習に使える地点は 1,536（福岡市の柱状図 327、KuniJiban 1,209。場所では福岡市内 865、周りの市町 671）。支持層に届いた地点 1,445、届かなかった地点 91。
- 外した理由：位置が無い 77、標準貫入試験が無い 70、DEM の値が無い 37、同じ調査の重なり 87。
- 孔口標高と DEM の差が 5 m 以上の地点 247（福岡市内 98）は `flag_elev=1` を付け、ユーザーの指示（2026-12-13「一旦それは外して進めてみて」）で E01 以降の学習と答え合わせから外している（`experiments/lib/common.py` の `EXCLUDE_FLAG_ELEV`）。
- 外したあと 1,289 地点（福岡市内 767、周りの市町 522）、工事 244。答え合わせは福岡市内で支持層に届いた 709 地点と届かなかった 58 地点。
- 日本測地系から直した KuniJiban の点 43（`<測地系>` が 0 の点）。

## 残っていること

- ~~標高の差が 5 m 以上の 98 地点（福岡市内）を確かめる~~ → E33 で確かめ、7 地点を戻した（2026-12-15。`data/derived/site_overrides.csv`、`scripts/build_dataset.py`）。孔口標高が仮の基準の地点は、特徴に使う標高（elev_m）を 5 m 標高にし、書かれた値は elev_written に残した。
