"""今のいちばんのモデル（ペアのモデル 2 つの平均、E47/mix_sp）を説明するページの図と数。

使い方: uv run python experiments/reports/model_pair/make_figs.py
入力:   data/derived/sites.csv・sites_wide.csv・spt_depths*.csv・terrain_features.csv・gsj_features_*.csv、data/gsj/strata_2013.csv、
        data/exp/{E38/avg3_xp,E42/all_iv,E47/mix_sp}/preds.csv、experiments/reports/model_explain/numbers.json（最寄りの孔・IDW16 の MAE）
出力:   experiments/reports/model_pair/figs/*.png、numbers.json
数の定義:
  参照の孔   推定の出発点に使う孔 = 学習に使う孔。dev（テスト用の孔を除く）で支持層（N 値 50 以上が下 3 m も続く最初の深さ）に届いた孔。
  MAE       spatial（1 km ブロック＋工事で 5 組、5 回）の、福岡市内で支持層に届いた地点。回ごとの MAE の 5 回の平均（compare.py と同じ）。
  区間      80% 区間に入った割合（5 回の (回, 地点) をまとめた割合）、幅 = 上限 − 下限の中央値（m）。
  例の地点  spatial の 1 回目・1 組目を学習して推定した答え合わせの地点のうち、学習の孔まで 500 m 未満で、近い 5 孔の深さの幅が 8 m 以上の地点から、
            最終の推定の誤差の絶対値が中央値に一番近い地点（選んだ規則で 1 つに決まる）。
  重要度     同じ 1 回目・1 組目の学習の木の gain を、列の組ごとに足して割合にしたもの。
"""
import csv
import importlib.util
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
sys.path.insert(0, str(ROOT / "experiments" / "E39_change_feats"))
from common import D, folds  # noqa: E402
from gbm2 import Feats  # noqa: E402
from runner import Ctx  # noqa: E402

OUT = Path(__file__).resolve().parent
FIG = OUT / "figs"
for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]:
    if Path(p).exists():
        font_manager.fontManager.addfont(p)
plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.bbox": "tight", "axes.titlesize": 12})
INK, MUT, ACC, BLUE, GRID = "#111111", "#777777", "#e8251a", "#1240e0", "#e6e6e6"
N = {}


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", facecolor="white")
    plt.close(fig)


_s = importlib.util.spec_from_file_location("e41", ROOT / "experiments/E41_pairwise/run.py")
e41 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(e41)

rows, X, cols, is_w, is_f, aux = e41.setup()
c = Ctx(rows)
reached = c.reached
city = c.in_city & ~is_f
around = ~c.in_city & ~is_f & ~is_w
N["参照の孔（学習に使う孔、支持層に届いた孔）"] = {
    "福岡市内": int((reached & city).sum()), "周りの市町": int((reached & around).sum()),
    "標高のずれのある孔（福岡市内と周り、5 m 標高に置き換えて使う）": int((reached & is_f).sum()),
    "広い範囲の KuniJiban": int((reached & is_w).sum()), "合計": int(reached.sum())}
N["産総研の孔（地層の特徴の元）"] = sum(1 for _ in csv.DictReader((ROOT / "data/gsj/strata_2013.csv").open(encoding="utf-8")))
terr = [h for h in next(csv.reader((D / "terrain_features.csv").open(encoding="utf-8")))[1:]]
g_terr = [c_ for c_ in cols if c_ in terr]
g_gsj = [c_ for c_ in cols if c_ not in terr]
F = Feats(c, X, cols, (), aux)
nb_names = [n for n in F.names if n not in cols]
pair_names = ["dist", "dx", "dy", "z_j", "ddem"] + list(F.names) + [f"diff_{n}" for n in cols]
N["列の数"] = {"地形（5 m 標高・地形分類）": len(g_terr), "産総研の地層": len(g_gsj), "近い孔（位置 2 を含む）": len(nb_names),
              "組の列（距離・東西・南北・相手の深さ・標高の差）": 5, "差の列（地形と地層の 自分 − 相手）": len(cols), "組の列の合計": len(pair_names)}

# ---- 1 回目・1 組目を学習して、例と重要度を作る
f = folds(rows, "spatial", 0)
tr = np.where((f != 0) & reached)[0]
te = np.where((f == 0) & c.in_city & ~c.flag & reached)[0]
c.train_all = np.where(f != 0)[0]
pmA = e41.pair_model(X, cols, aux)
pmB = e41.pair_model(X, cols, aux, tgt="log", nl=7, ne=800)
oA, oB = pmA(c, tr, te), pmB(c, tr, te)
pred = (oA["pred"] + oB["pred"]) / 2
N["1 回目・1 組目"] = {"学習の孔": int(len(tr)), "学習の組（孔 × 近い 5 孔）": oA["n_pairs"], "答え合わせの地点": int(len(te)),
                     "MAE": round(float(np.abs(pred - c.z[te]).mean()), 3)}

grp_of = {}
for n in ["dist", "dx", "dy", "z_j"]:
    grp_of[n] = "相手の孔（深さ・距離・向き）"
grp_of["ddem"] = "5 m 標高の差（自分 − 相手）"
for n in nb_names:
    grp_of[n] = "自分のまわりの孔（近い 5 孔の深さ・平均など）" if n not in ("x", "y") else "自分の位置"
for n in g_terr:
    grp_of[n] = "自分の地形"
for n in g_gsj:
    grp_of[n] = "自分の地層（産総研）"
for n in cols:
    grp_of[f"diff_{n}"] = "地形の差" if n in terr else "地層の差"
imp = {}
for key, o in (("深さの差", oA), ("log の差", oB)):
    g = o["models"][0].booster_.feature_importance("gain")
    acc = {}
    for n, v in zip(pair_names, g):
        acc[grp_of[n]] = acc.get(grp_of[n], 0) + v
    s = sum(acc.values())
    imp[key] = {k: round(v / s, 4) for k, v in sorted(acc.items(), key=lambda x: -x[1])}
N["重要度（gain の割合、1 回目・1 組目）"] = imp

order = list(imp["深さの差"].keys())
fig, ax = plt.subplots(figsize=(7.6, 4.2))
yy = np.arange(len(order))
ax.barh(yy - 0.2, [imp["深さの差"][k] * 100 for k in order], 0.4, color=INK, label="深さの差を学ぶモデル")
ax.barh(yy + 0.2, [imp["log の差"].get(k, 0) * 100 for k in order], 0.4, color=BLUE, label="log の差を学ぶモデル")
ax.set_yticks(yy, order)
ax.invert_yaxis()
ax.set_xlabel("木の分かれ目に使われた度合い（gain の割合、%）")
ax.legend(frameon=False, loc="lower right")
ax.grid(axis="x", color=GRID)
save(fig, "f3_importance")

# 例の地点
jt, dt = oA["jt"], oA["dt"]
zr = c.z[jt].max(1) - c.z[jt].min(1)
dmin = dt[:, 0]
err = np.abs(pred - c.z[te])
cand = np.where((dmin < 0.5) & (zr >= 8))[0]
i = cand[np.argmin(np.abs(err[cand] - np.median(err[cand])))]
t = te[i]
ex = {"site": c.site[t], "本当の深さ": round(float(c.z[t]), 2), "推定（2 つの平均）": round(float(pred[i]), 2),
      "深さの差のモデル": round(float(oA["pred"][i]), 2), "log の差のモデル": round(float(oB["pred"][i]), 2),
      "近い 5 孔": [{"距離 km": round(float(dt[i, k]), 3), "深さ": round(float(c.z[jt[i, k]]), 2),
                  "5 m 標高の差（自分 − 相手）": round(float(aux["dem"][t] - aux["dem"][jt[i, k]]), 2),
                  "推定（深さの差）": round(float(oA["est"][i, k]), 2), "推定（log の差）": round(float(oB["est"][i, k]), 2)} for k in range(5)],
      "近い 5 孔の深さの単純な平均": round(float(c.z[jt[i]].mean()), 2), "候補の地点の数": int(len(cand))}
N["例の地点"] = ex

fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.3), gridspec_kw={"width_ratios": [1, 1.35]})
p0 = c.xy[t]
for k in range(5):
    q = c.xy[jt[i, k]] - p0
    a1.plot([0, q[0] * 1000], [0, q[1] * 1000], color=GRID, lw=1, zorder=1)
    a1.scatter(q[0] * 1000, q[1] * 1000, s=70, color=INK, zorder=3)
    a1.annotate(f"{k+1}", (q[0] * 1000, q[1] * 1000), xytext=(0, 9 if k % 2 == 0 else -17), textcoords="offset points", fontsize=10.5, ha="center")
a1.scatter(0, 0, s=150, marker="*", color=ACC, zorder=4)
a1.annotate("推定する地点", (0, 0), xytext=(6, -14), textcoords="offset points", color=ACC, fontsize=10)
a1.set_aspect("equal")
lim = max(np.abs(c.xy[jt[i]] - p0).max() * 1000 * 1.35, 100)
a1.set_xlim(-lim, lim); a1.set_ylim(-lim, lim)
a1.set_xlabel("東西（m）"); a1.set_ylabel("南北（m）")
a1.set_title("推定する地点と近い 5 孔（番号は右と同じ）", loc="left")
ks = np.arange(5)
for k in ks:
    z0, ea, eb = c.z[jt[i, k]], oA["est"][i, k], oB["est"][i, k]
    a2.plot([z0, ea], [k - 0.12, k - 0.12], color=INK, lw=1.4)
    a2.plot([z0, eb], [k + 0.12, k + 0.12], color=BLUE, lw=1.4)
    a2.scatter([z0], [k], s=55, facecolor="white", edgecolor=INK, zorder=3)
    a2.scatter([ea], [k - 0.12], s=30, color=INK, zorder=3)
    a2.scatter([eb], [k + 0.12], s=30, color=BLUE, zorder=3)
a2.axvline(c.z[t], color=ACC, lw=2)
a2.axvline(pred[i], color=INK, lw=1.2, ls="--")
a2.text(c.z[t], -0.85, f"本当 {c.z[t]:.1f} m", color=ACC, ha="center", fontsize=10)
a2.text(pred[i], 4.75, f"推定 {pred[i]:.1f} m", color=INK, ha="center", fontsize=10)
a2.set_yticks(ks, [f"孔{k+1}（{dt[i,k]*1000:.0f} m 先）" for k in ks])
a2.set_ylim(5.1, -1.2)
a2.set_xlabel("支持層の深さ（m）")
a2.set_title("○ 相手の孔の深さ → ● 差を足した推定（黒：深さの差、青：log の差）", loc="left", fontsize=10.5)
a2.grid(axis="x", color=GRID)
save(fig, "f2_example")

# ---- 参照の孔の地図
fig, (b1, b2) = plt.subplots(1, 2, figsize=(10.5, 5.0), gridspec_kw={"width_ratios": [1, 1.25]})
lon = np.array([float(r["lon"]) for r in rows]); lat = np.array([float(r["lat"]) for r in rows])
G = [(reached & is_w, "#bbbbbb", 4, "広い範囲の KuniJiban"), (reached & around, BLUE, 7, "周りの市町"),
     (reached & is_f, "#f0a000", 7, "標高のずれのある孔"), (reached & city, INK, 7, "福岡市内")]
gs_ = [r for r in csv.DictReader((ROOT / "data/gsj/strata_2013.csv").open(encoding="utf-8"))]
glon = np.array([float(r["lon"]) for r in gs_]); glat = np.array([float(r["lat"]) for r in gs_])
GJ = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
for ax in (b1, b2):
    for feat in GJ["features"]:
        if not feat["properties"].get("city"):
            continue
        gg = feat["geometry"]
        for poly in (gg["coordinates"] if gg["type"] == "MultiPolygon" else [gg["coordinates"]]):
            a_ = np.array(poly[0])
            ax.plot(a_[:, 0], a_[:, 1], color="#999999", lw=0.6, zorder=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    for m, col, s, lab in G:
        ax.scatter(lon[m], lat[m], s=s, color=col, label=f"{lab}（{m.sum()}）", linewidths=0)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_aspect(1 / math.cos(math.radians(33.6)))
b2.scatter(glon, glat, s=3, color=ACC, alpha=0.5, label=f"産総研の孔（地層の特徴だけに使う、{len(gs_)}）", linewidths=0)
b2.set_xlim(130.12, 130.56); b2.set_ylim(33.42, 33.72)
b1.add_patch(plt.Rectangle((130.12, 33.42), 0.44, 0.30, fill=False, color=ACC, lw=1.2))
b1.set_title("全体（赤い枠が右の範囲）", loc="left")
b2.set_title("福岡市のまわり（灰色の線は区の境）", loc="left")
b2.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=9.5, markerscale=2)
save(fig, "f1_data")

# ---- 成績
def mae_bands(run):
    out = {}
    with (ROOT / "data/exp" / run / "preds.csv").open(encoding="utf-8") as fh:
        P = [r for r in csv.DictReader(fh) if r["split"] == "spatial" and r["reached"] == "1"]
    def band(d):
        return "0〜250 m" if d < 0.25 else "250〜500 m" if d < 0.5 else "500 m〜1 km" if d < 1 else "1 km より遠い"
    for b in ["全体", "0〜250 m", "250〜500 m", "500 m〜1 km", "1 km より遠い"]:
        per = []
        for s_ in range(5):
            e = [abs(float(r["pred"]) - float(r["z"])) for r in P if int(r["seed"]) == s_ and (b == "全体" or band(float(r["dmin_city_km"])) == b)]
            per.append(np.mean(e))
        out[b] = round(float(np.mean(per)), 3)
    cov = np.mean([float(r["lo"]) <= float(r["z"]) <= float(r["hi"]) for r in P])
    out["80% 区間に入った割合"] = round(float(cov), 3)
    out["区間の幅の中央値 m"] = round(float(np.median([float(r["hi"]) - float(r["lo"]) for r in P])), 1)
    return out


S = {"前のいちばん（深さを直接当てる 3 つの平均）": mae_bands("E38/avg3_xp"), "今のいちばん（ペアのモデル 2 つの平均）": mae_bands("E47/mix_sp")}
old = json.loads((ROOT / "experiments/reports/model_explain/numbers.json").read_text(encoding="utf-8"))["方法ごとの MAE（spatial、5 回の地点をまとめた平均）"]
S["最寄りの孔の深さ"] = {k: v for k, v in old["nearest"].items() if not k.startswith("答え")}
S["近い 16 孔の距離の重み付き平均"] = {k: v for k, v in old["idw16"].items() if not k.startswith("答え")}
N["MAE（spatial）"] = S
bands = ["0〜250 m", "250〜500 m", "500 m〜1 km", "1 km より遠い"]
names = ["最寄りの孔の深さ", "近い 16 孔の距離の重み付き平均", "前のいちばん（深さを直接当てる 3 つの平均）", "今のいちばん（ペアのモデル 2 つの平均）"]
colors = ["#cccccc", "#999999", INK, ACC]
fig, ax = plt.subplots(figsize=(8.6, 3.9))
w = 0.2
for j, (n, col) in enumerate(zip(names, colors)):
    v = [S[n][b] for b in bands]
    ax.bar(np.arange(4) + (j - 1.5) * w, v, w, color=col, label=n)
    if j == 3:
        for x_, y_ in zip(np.arange(4) + (j - 1.5) * w, v):
            ax.text(x_, y_ + 0.1, f"{y_:.1f}", ha="center", fontsize=9.5, color=ACC)
ax.set_xticks(np.arange(4), [f"学習の孔まで\n{b}" for b in bands])
ax.set_ylabel("平均の誤差（m）")
ax.legend(frameon=False, fontsize=9.5, ncol=2, loc="upper left")
ax.set_ylim(0, 10)
ax.grid(axis="y", color=GRID)
save(fig, "f4_scores")

(OUT / "numbers.json").write_text(json.dumps(N, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(N, ensure_ascii=False, indent=1))
