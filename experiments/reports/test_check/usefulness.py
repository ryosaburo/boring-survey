"""公式のモデル（E38/avg3_xp）のテストの推定で、深さの 3 区分（5 m 未満・5〜15 m・15 m 以上）をどれだけ当てたか。
モデルの選択には使わない（推定は 2026-12-18 の 1 回きりのもの）。
使い方: uv run python experiments/reports/test_check/usefulness.py
入力:   data/exp/E38/avg3_xp__test/preds.csv（支持層に届いた 138 地点）
出力:   experiments/reports/test_check/usefulness.json
数の定義:
  区分の表      行 = 本当の区分、列 = 推定の区分、値 = 地点の数。
  深い所の警告  本当に 15 m 以上の地点で、80% 区間の上の端（hi）が 15 m 以上だった割合（「深いかもしれない」と言えたか）。
  空振り        本当は 15 m 未満なのに、hi が 15 m 以上だった地点の数。
  2 m 以内      推定と本当の差が 2 m 以内の地点の割合（5 m 以内も）。
"""
import csv, json
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
R = [x for x in csv.DictReader((ROOT / "data/exp/E38/avg3_xp__test/preds.csv").open(encoding="utf-8")) if x["reached"] == "1"]
z = np.array([float(x["z"]) for x in R]); p = np.array([float(x["pred"]) for x in R]); hi = np.array([float(x["hi"]) for x in R])
cut = lambda v: np.digitize(v, [5, 15])
names = ["5 m 未満", "5〜15 m", "15 m 以上"]
tab = {names[i]: {names[j]: int(((cut(z) == i) & (cut(p) == j)).sum()) for j in range(3)} for i in range(3)}
deep = z >= 15
out = {"地点": len(R), "区分の表（行=本当、列=推定）": tab,
       "区分が合った割合": round(float((cut(z) == cut(p)).mean()), 3),
       "本当に15m以上の地点": int(deep.sum()),
       "そのうち推定も15m以上": int((p[deep] >= 15).sum()),
       "そのうち80%区間の上の端が15m以上（深い所の警告）": int((hi[deep] >= 15).sum()),
       "本当は15m未満の地点で80%区間の上の端が15m以上（空振り）": int((hi[~deep] >= 15).sum()),
       "本当は15m未満の地点": int((~deep).sum()),
       "推定が15m以上の地点": int((p >= 15).sum()),
       "そのうち本当に15m以上": int((z[p >= 15] >= 15).sum()),
       "差が2m以内の割合": round(float((abs(p - z) <= 2).mean()), 3),
       "差が5m以内の割合": round(float((abs(p - z) <= 5).mean()), 3),
       "推定の範囲": [round(float(p.min()), 1), round(float(p.max()), 1)], "本当の範囲": [round(float(z.min()), 1), round(float(z.max()), 1)]}
(Path(__file__).parent / "usefulness.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
