"""特徴量 68 項目の一覧表（まとまり・列名・意味・順位相関・重要度）を features_68.csv に書く。
相関は numbers.json（学習の福岡市内 590 地点、スピアマン）、重要度は E51 nb_t_g の gain の割合。
使い方: python3 experiments/reports/slides_fig/feature_table.py"""
import csv, json, re
from pathlib import Path
H = Path(__file__).parent
C = next(v for k, v in json.loads((H / "numbers.json").read_text(encoding="utf-8")).items() if k.startswith("順位相関"))
R = json.loads((H.parents[1] / "E51_redo_n50c3/results/nb_t_g/results.json").read_text(encoding="utf-8"))
I = next(v for k, v in R.items() if k.startswith("重要度"))
L = {"alluvium": "沖積層の底", "upper_pleist": "上部更新統の底", "suzaki": "須崎層の底", "nakabaru": "仲原礫層の底", "bedrock": "基盤岩の上面"}
FIX = {"x": "位置（東西、km）", "y": "位置（南北、km）", "z_mean5": "近い 5 地点の支持層の深度の平均（m）", "z_std5": "近い 5 地点の支持層の深度のばらつき（標準偏差、m）",
       "idw16": "近い 16 地点の支持層の深度の、距離の逆数で重み付けした平均（m）", "n_500m": "500 m 以内の地点の数", "elev": "標高（m）", "std_500": "半径 500 m の標高のばらつき（標準偏差、m）",
       "slope": "傾き（度）", "min_1000": "半径 1000 m の最低標高（m）", "elev_above_min": "半径 1000 m の最低標高との差（m）", "nodata_1000": "半径 1000 m で標高の無い所（海など）の割合",
       "dist_nodata": "標高の無い所までの距離（km、1 km で打ち切り）", "gs_n500": "500 m 以内の産総研のボーリングの本数"}


def mean(k):
    if k in FIX: return FIX[k]
    if m := re.fullmatch(r"([zd])(\d)", k): return f"{m[2]} 番目に近い地点" + ("の支持層の深度（m）" if m[1] == "z" else "までの距離（km）")
    if m := re.fullmatch(r"(mean|rel)_(\d+)", k): return f"半径 {m[2]} m の平均標高" + ("（m）" if m[1] == "mean" else "との差（m）")
    if m := re.fullmatch(r"(lfa?)_(.+)", k): return ("自然" if m[1] == "lf" else "人工") + f"の地形の分類が「{ {'none': '分類なし', 'other': 'その他'}.get(m[2], m[2]) }」か（1 / 0）"
    m = re.fullmatch(r"(gsh?)_(.+)_(depth|d1|cens)", k)
    n = L[m[2]]
    if m[3] == "d1": return f"{n}が分かる一番近い産総研のボーリングまでの距離（km）"
    if m[3] == "cens": return f"近い 8 本のうち、{n}まで掘れていない割合"
    return f"{n}の深度（m、" + ("地表を基準に計算）" if m[1] == "gsh" else "標高を基準に計算）")


g = lambda k: "地層" if k.startswith("gs") else "近くのボーリング" if re.fullmatch(r"x|y|[zd]\d|z_mean5|z_std5|idw16|n_500m", k) else "地形"  # noqa: E731
O = ["近くのボーリング", "地形", "地層"]
rows = sorted(({"まとまり": g(k), "列名": k, "意味": mean(k), "深度との順位相関": C.get(k, ""), "重要度（%）": round(100 * v, 2)} for k, v in I.items()), key=lambda r: (O.index(r["まとまり"]), -r["重要度（%）"]))
rows = [{"番号": i + 1, **r} for i, r in enumerate(rows)]
assert len(rows) == 68 and [sum(r["まとまり"] == o for r in rows) for o in O] == [16, 31, 21]
with (H / "features_68.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
print(len(rows)); [print(*r.values(), sep=" | ") for r in rows]
