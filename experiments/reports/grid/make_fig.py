"""release/grid.json（250 m の格子の推定）の地図。

使い方: uv run python experiments/reports/grid/make_fig.py
入力:   release/grid.json、data/derived/base_fukuoka.geojson、data/derived/sites.csv（市内の孔の位置）
出力:   experiments/reports/grid/grid_map.png、grid_stats.json（区間の幅と、推定の深さ・孔までの距離との相関）
図の主張: 推定の深さは博多湾沿いの埋立地と低地で深く、80% 区間はおもに推定が深い所で広い（区間を log(1 + 深さ) の残差で作るため）。左は推定の深さ（m）、右は 80% 区間の幅（上限 − 下限、m）。
"""
import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]:
    if Path(p).exists():
        font_manager.fontManager.addfont(p)
plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 11, "figure.dpi": 150, "savefig.bbox": "tight"})
g = json.loads((ROOT / "release/grid.json").read_text(encoding="utf-8"))
A = np.array([[r[0], r[1], r[3], r[4], r[5]] for r in g["rows"]])
GJ = json.loads((ROOT / "data/derived/base_fukuoka.geojson").read_text(encoding="utf-8"))
S = [r for r in csv.DictReader((ROOT / "data/derived/sites.csv").open(encoding="utf-8")) if r["lat"] and r["in_city"] == "1" and r["use"] == "1"]
fig, axs = plt.subplots(1, 2, figsize=(11, 5.2))
for ax, v, lab, cm, vmax in [(axs[0], A[:, 2], "推定の深さ（m）", "viridis_r", 30), (axs[1], A[:, 4] - A[:, 3], "80% 区間の幅（m）", "magma_r", 30)]:
    sc = ax.scatter(A[:, 1], A[:, 0], c=np.clip(v, 0, vmax), s=9, marker="s", cmap=cm, vmin=0, vmax=vmax, linewidths=0)
    for f in GJ["features"]:
        if not f["properties"].get("city"):
            continue
        gg = f["geometry"]
        for poly in (gg["coordinates"] if gg["type"] == "MultiPolygon" else [gg["coordinates"]]):
            a = np.array(poly[0])
            ax.plot(a[:, 0], a[:, 1], color="#555555", lw=0.5)
    if ax is axs[1]:
        ax.scatter([float(r["lon"]) for r in S], [float(r["lat"]) for r in S], s=2, color="#1240e0", label="福岡市内の孔")
        ax.legend(frameon=False, loc="lower left", markerscale=4)
    ax.set_xlim(130.15, 130.52); ax.set_ylim(33.45, 33.70)
    ax.set_aspect(1 / math.cos(math.radians(33.6)))
    ax.set_xticks([]); ax.set_yticks([])
    for s_ in ax.spines.values():
        s_.set_visible(False)
    cb = fig.colorbar(sc, ax=ax, shrink=0.7)
    cb.set_label(lab + "（30 以上は同じ色）")
fig.savefig(Path(__file__).parent / "grid_map.png", facecolor="white")

W = A[:, 4] - A[:, 3]
D_ = np.array([r[6] for r in g["rows"]])
(Path(__file__).parent / "grid_stats.json").write_text(json.dumps({
    "格子の点": len(A), "区間の幅と推定の深さの相関": round(float(np.corrcoef(W, A[:, 2])[0, 1]), 3),
    "区間の幅と市内の孔までの距離の相関": round(float(np.corrcoef(W, D_)[0, 1]), 3)}, ensure_ascii=False, indent=1), encoding="utf-8")
