"""今のいちばんのモデル（E38/avg3_xp、支持層 = N 値 50 以上が下 3 m も続く最初の深さ）を説明するページの図と数。

使い方: uv run python experiments/reports/model_explain/make_figs.py
入力:   data/exp/E38/avg3_xp/preds.csv（交差検証の地点ごとの推定）、experiments/E38_n50c3/results/avg3_xp/results.json、
        data/derived/sites.csv・sites_wide.csv・spt_depths.csv、data/gsj/strata_2013.csv、data/derived/base_fukuoka.geojson、
        data/artifacts/福岡市地質データ_20261213/boreholes.json（柱状図の例）
出力:   experiments/reports/model_explain/figs/*.png、numbers.json
数の定義:
  誤差      推定 − 本当の深さ（m）。MAE は spatial（1 km ブロック＋工事で 5 組、5 回）の、福岡市内で支持層に届いた地点。
  深さの組   本当の深さで分けた組ごとの、5 回分すべての (回, 地点) の平均。
  近い孔どうしの差  dev の届いた地点（福岡市内＋周り）で、別の工事の 2 孔の組の |深さの差| の平均を、2 孔の距離の帯ごとに出す。
            同じ場所でも孔が違えばこれだけ違う、という目安（推定の誤差の下限の目安は、この値 ÷ √2。2 孔が同じ平均のまわりに
            独立にばらつくとしたときの、1 孔の平均からのずれ）。
  簡単な方法 最寄りの孔の値、近い 16 孔の距離の逆数の重み付き平均。E38 と同じ組（common.folds、spatial、5 回）・同じ答え合わせの地点で数える。
            学習の側は、その回の学習の組の届いた地点（市内と周り。標高のずれの地点と広い範囲の地点は使わない）。
"""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from scipy.spatial.distance import cdist  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from common import D, KX, KY, LAT0, LON0, band_of, folds, load  # noqa: E402

OUT = Path(__file__).resolve().parent
FIG = OUT / "figs"
for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]:
    if Path(p).exists():
        font_manager.fontManager.addfont(p)
plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.bbox": "tight", "axes.titlesize": 12})
INK, MUT, ACC, BLUE, GRID = "#111111", "#777777", "#e8251a", "#1240e0", "#e6e6e6"
CMAP = "viridis_r"
N = {}


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", facecolor="white")
    plt.close(fig)


def outlines(ax):
    G = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    for f in G["features"]:
        if not f["properties"].get("city"):
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            a = np.array(poly[0])
            ax.plot(a[:, 0], a[:, 1], color="#999999", lw=0.6, zorder=1)


def city_ax(ax):
    outlines(ax)
    ax.set_xlim(130.12, 130.56)
    ax.set_ylim(33.42, 33.72)
    ax.set_aspect(1 / math.cos(math.radians(33.6)))
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


# ---------- 読み込み ----------
T = "n50c3"
rows = load(target=T)  # dev、標高のずれの地点を除く（答え合わせと同じ地点の集まり）
S = {r["site"]: r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8"))}
SP = {r["site"]: r for r in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
P = list(csv.DictReader((ROOT / "data/exp/E38/avg3_xp/preds.csv").open(encoding="utf-8")))
P = [p for p in P if p["split"] == "spatial"]
R = json.loads((ROOT / "experiments/E38_n50c3/results/avg3_xp/results.json").read_text(encoding="utf-8"))
for p in P:
    for k in ("z", "pred", "lo", "hi", "dmin_city_km"):
        p[k] = float(p[k])
    p["reached"] = p["reached"] == "1"
Pr = [p for p in P if p["reached"]]
N["MAE（results.json）"] = R["成績"]["spatial"]["全体"]["MAE"]["平均"]
N["MAE（preds から）"] = round(float(np.mean([abs(p["pred"] - p["z"]) for p in Pr])), 3)
N["答え合わせの地点（届いた、1 回あたり）"] = len(Pr) // 5

# ---------- 図 1：データの地図 ----------
wide = [r for r in csv.DictReader((D / "sites_wide.csv").open(encoding="utf-8")) if r["use"] == "1"]
gsj = [r for r in csv.DictReader((ROOT / "data/gsj/strata_2013.csv").open(encoding="utf-8"))]
city_dev = [r for r in rows if r["in_city"]]
around = [r for r in rows if not r["in_city"]]
hold = [r for r in load(part="all", target=T) if r["part"] == "test"]
fig, ax = plt.subplots(figsize=(7.2, 6.2))
city_ax(ax)
ax.scatter([float(r["lon"]) for r in gsj], [float(r["lat"]) for r in gsj], s=2, c="#c9c9c9", lw=0, zorder=2, label=f"産総研の孔 {len(gsj):,}")
ax.scatter([float(r["lon"]) for r in around], [float(r["lat"]) for r in around], s=7, c="#8a8a8a", lw=0, zorder=3, label=f"周りの市町の孔 {len(around):,}")
z = np.array([r["z"] if r["reached"] else np.nan for r in city_dev])
sc = ax.scatter([float(r["lon"]) for r in city_dev], [float(r["lat"]) for r in city_dev], s=10, c=z, cmap=CMAP, vmin=0, vmax=35, lw=0, zorder=4,
                label=f"福岡市内の孔 {len(city_dev):,}")
ax.scatter([float(r["lon"]) for r in hold], [float(r["lat"]) for r in hold], s=22, facecolors="none", edgecolors=ACC, lw=0.9, zorder=5,
           label=f"取り分けたテスト用 {len(hold)}")
cb = fig.colorbar(sc, ax=ax, shrink=0.6, pad=0.01)
cb.set_label("支持層の深さ（m）")
ax.legend(loc="lower left", fontsize=9, frameon=False, markerscale=1.6)
save(fig, "f1_data_map")
N["福岡市内の孔（dev、標高のずれを除く）"] = len(city_dev)
N["周りの市町の孔（dev）"] = len(around)
N["テスト用の孔"] = len(hold)
N["産総研の孔"] = len(gsj)
N["広い範囲の KuniJiban（学習にだけ）"] = R["設定"]["広い範囲の地点"]
N["標高のずれで学習にだけ使う孔"] = R["設定"]["外した地点"]

# ---------- 図 2：支持層の定義（柱状図の例） ----------
BJ = json.loads((ROOT / "data/artifacts/福岡市地質データ_20261213/boreholes.json").read_text(encoding="utf-8"))
ex_id = "425b0758"
b = next(x for x in BJ if x["id"] == ex_id)
dep = np.array([s["depth_m"] for s in b["spt"] if s.get("n_value") is not None])
nv = np.array([min(s["n_value"], 60) for s in b["spt"] if s.get("n_value") is not None])
n50, c3 = float(SP["city_" + ex_id]["n50_depth"]), float(SP["city_" + ex_id]["n50c3_depth"])
fig, ax = plt.subplots(figsize=(5.2, 6.4))
ax.barh(dep, nv, height=0.6, color=["#111111" if v >= 50 else "#9aa4c4" for v in nv])
ax.axvline(50, color=MUT, lw=0.8, ls="--")
ax.text(50.5, dep.min() - 0.3, "N 値 50", color=MUT, fontsize=9, va="bottom")
ax.axhline(n50, color=BLUE, lw=1.6)
ax.text(52, n50 - 0.35, f"前の定義：初めて 50 に\n達した深さ {n50:.1f} m", color=BLUE, va="bottom", fontsize=9.5)
ax.axhline(c3, color=ACC, lw=2.2)
ax.text(52, c3 - 0.35, f"今の定義：50 以上が\n下 3 m 続く深さ {c3:.1f} m", color=ACC, va="bottom", fontsize=9.5, fontweight="bold")
ax.set_ylim(dep.max() + 1.5, 0)
ax.set_xlim(0, 82)
ax.set_xlabel("N 値（60 で打ち切り）")
ax.set_ylabel("深さ（m）")
ax.set_title(f"{b['source_title'][:24]}…", loc="left", fontsize=10, color=MUT)
save(fig, "f2_definition")
diff = [(float(v["n50c3_depth"]) - float(v["n50_depth"])) for s, v in SP.items() if v["n50_depth"] and v["n50c3_depth"] and s in {r["site"] for r in rows}]
N["2 つの定義の深さが違う孔の割合（dev、両方届いた孔）"] = round(float(np.mean(np.array(diff) > 0)), 3)
N["2 つの定義の差の中央値（違う孔だけ、m）"] = float(np.median([d for d in diff if d > 0]))

# ---------- 図 3：交差検証の分け方（seed 0） ----------
f0 = folds(rows, "spatial", 0)
rng = np.random.default_rng(0)
ox, oy = rng.uniform(0, 1, 2)
cols5 = ["#1240e0", "#e8251a", "#111111", "#f2a900", "#22a06b"]
fig, ax = plt.subplots(figsize=(7.2, 6.2))
city_ax(ax)
for r, g in zip(rows, f0):
    ax.scatter(float(r["lon"]), float(r["lat"]), s=8, c=cols5[g], lw=0, zorder=3)
for i in range(-20, 20):
    xk = (i - ox) / KX + LON0
    yk = (i - oy) / KY + LAT0
    ax.axvline(xk, color=GRID, lw=0.5, zorder=0)
    ax.axhline(yk, color=GRID, lw=0.5, zorder=0)
ax.set_title("色 = 組（5 組）。1 km の升ごとに組を決め、同じ工事の孔は 1 つの組にまとめる", fontsize=10, loc="left")
save(fig, "f3_cv_blocks")

# ---------- 図 4：近い孔の特徴の作り方（例） ----------
xy = np.array([[r["x"], r["y"]] for r in rows])
zz = np.array([r["z"] for r in rows])
reached = np.array([r["reached"] for r in rows])
proj = np.array([r["project"] for r in rows])
site_i = {r["site"]: i for i, r in enumerate(rows)}
def spread(p):
    i = site_i[p["site"]]
    pl = np.where((f0 != f0[i]) & reached)[0]
    o_ = np.argsort(cdist(xy[[i]], xy[pl])[0])[:5]
    v = xy[pl[o_]] - xy[i]
    ang = np.sort(np.arctan2(v[:, 1], v[:, 0]))
    gaps = np.diff(np.concatenate([ang, ang[:1] + 2 * np.pi]))
    dd_ = cdist(xy[[i]], xy[pl])[0][o_]
    return gaps.max() + (10 if dd_[4] > 0.6 else 0)  # 一番大きい角度の空き（小さいほど周りを囲む）。5 孔目が 600 m より遠い例は選ばない


cand = [p for p in Pr if p["seed"] == "0" and 0.15 < p["dmin_city_km"] < 0.5 and 8 < p["z"] < 20 and abs(p["pred"] - p["z"]) < 2.5]
ex = min(cand, key=spread)
ti = site_i[ex["site"]]
pool = np.where((f0 != f0[ti]) & reached)[0]
d = cdist(xy[[ti]], xy[pool])[0]
o = np.argsort(d)
near5 = pool[o[:5]]
fig, ax = plt.subplots(figsize=(6.6, 5.6))
win = max(0.6, float(d[o[4]]) * 1.7)
m = (np.abs(xy[pool, 0] - xy[ti, 0]) < win) & (np.abs(xy[pool, 1] - xy[ti, 1]) < win)
ax.scatter(xy[pool[m], 0], xy[pool[m], 1], s=14, c=zz[pool[m]], cmap=CMAP, vmin=0, vmax=35, lw=0, zorder=2)
for j in near5:
    ax.plot([xy[ti, 0], xy[j, 0]], [xy[ti, 1], xy[j, 1]], color=INK, lw=0.8, zorder=1)
    v = xy[j] - xy[ti]
    u = v / max(np.linalg.norm(v), 1e-6)
    ax.annotate(f"{zz[j]:.1f} m", xy[j], xytext=(u[0] * 22, u[1] * 22), textcoords="offset points", ha="center", va="center", fontsize=9,
                color=INK, zorder=4, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
ax.scatter([xy[ti, 0]], [xy[ti, 1]], s=120, marker="*", c=ACC, zorder=5)
ax.text(xy[ti, 0] + win * 0.05, xy[ti, 1] - win * 0.12, f"推定したい地点\n本当 {ex['z']:.1f} m／推定 {ex['pred']:.1f} m", color=ACC, fontsize=9.5, zorder=5)
circ = plt.Circle((xy[ti, 0], xy[ti, 1]), 0.5, fill=False, ls="--", color=MUT, lw=0.8)
ax.add_patch(circ)
ax.text(xy[ti, 0], xy[ti, 1] + 0.52, "500 m", color=MUT, fontsize=8.5, ha="center")
ax.set_xlim(xy[ti, 0] - win, xy[ti, 0] + win); ax.set_ylim(xy[ti, 1] - win, xy[ti, 1] + win)
ax.set_aspect(1); ax.set_xlabel("東西（km）"); ax.set_ylabel("南北（km）")
ax.set_title("線で結んだ 5 孔の深さと距離が、そのまま特徴の列になる（色 = 深さ）", fontsize=10, loc="left")
save(fig, "f4_neighbors")
N["例の地点"] = {"site": ex["site"], "本当": ex["z"], "推定": ex["pred"], "近い 5 孔の深さ": [round(float(zz[j]), 2) for j in near5],
               "近い 5 孔の距離 km": [round(float(d[o[k]]), 3) for k in range(5)]}

# ---------- 簡単な方法（同じ組） ----------
base = defaultdict(list)
for seed in range(5):
    f = folds(rows, "spatial", seed)
    for k in range(5):
        tr = np.where((f != k) & reached)[0]
        te = np.where((f == k) & reached & np.array([r["in_city"] for r in rows]))[0]
        if not len(te):
            continue
        dd = cdist(xy[te], xy[tr])
        oo = np.argsort(dd, 1)[:, :16]
        dk = np.take_along_axis(dd, oo, 1)
        zk = zz[tr][oo]
        w = 1 / np.maximum(dk, 1e-3)
        city_tr = np.array([j for j in tr if rows[j]["in_city"]])
        dc = cdist(xy[te], xy[city_tr]).min(1)
        for j, i in enumerate(te):
            base["nearest"].append((band_of(dc[j]), abs(zk[j, 0] - zz[i])))
            base["idw16"].append((band_of(dc[j]), abs((w[j] * zk[j]).sum() / w[j].sum() - zz[i])))
bands = ["0〜250 m", "250〜500 m", "500 m〜1 km", "1 km より遠い"]
tab = {}
for name, v in base.items():
    tab[name] = {"全体": round(float(np.mean([e for _, e in v])), 3), **{b_: round(float(np.mean([e for bb, e in v if bb == b_])), 3) for b_ in bands}}
    tab[name]["答え合わせの数（5 回の合計）"] = len(v)
tab["E38/avg3_xp"] = {"全体": N["MAE（preds から）"], **{b_: round(float(np.mean([abs(p["pred"] - p["z"]) for p in Pr if band_of(p["dmin_city_km"]) == b_])), 3) for b_ in bands}}
N["方法ごとの MAE（spatial、5 回の地点をまとめた平均）"] = tab

# ---------- 近い孔どうしの差（下限の目安） ----------
rr = np.where(reached)[0]
dd = cdist(xy[rr], xy[rr])
iu = np.triu_indices(len(rr), 1)
dist = dd[iu]
diffp = proj[rr][iu[0]] != proj[rr][iu[1]]
dz = np.abs(zz[rr][iu[0]] - zz[rr][iu[1]])
pb = [(0, 0.05), (0.05, 0.1), (0.1, 0.25), (0.25, 0.5), (0.5, 1.0), (1.0, 2.0)]
pair = []
for a, b_ in pb:
    s = diffp & (dist >= a) & (dist < b_)
    pair.append({"帯": f"{int(a*1000)}〜{int(b_*1000)} m", "組の数": int(s.sum()), "|差| の平均": round(float(dz[s].mean()), 2),
                 "÷√2": round(float(dz[s].mean() / math.sqrt(2)), 2)})
N["別の工事の 2 孔の深さの差（距離の帯ごと）"] = pair

# ---------- 図 5：推定と本当 ----------
zt = np.array([p["z"] for p in Pr]); pt = np.array([p["pred"] for p in Pr])
fig, ax = plt.subplots(figsize=(5.8, 5.6))
ax.scatter(zt, pt, s=5, alpha=0.25, c=INK, lw=0)
ax.plot([0, 50], [0, 50], color=ACC, lw=1.2)
bins = np.arange(0, 46, 3)
mid, med = [], []
for a in bins:
    s = (zt >= a) & (zt < a + 3)
    if s.sum() >= 10:
        mid.append(a + 1.5); med.append(np.median(pt[s]))
ax.plot(mid, med, color=BLUE, lw=2.2)
ax.text(36, 37.5, "当たれば この線の上", color=ACC, fontsize=9.5, rotation=40)
ax.text(31, 20.5, "推定の中央値\n（本当の深さ 3 m ごと）", color=BLUE, fontsize=9.5)
ax.set_xlim(0, 48); ax.set_ylim(0, 48); ax.set_aspect(1)
ax.set_xlabel("本当の支持層の深さ（m）"); ax.set_ylabel("推定（m）")
save(fig, "f5_pred_vs_true")

# ---------- 図 6：本当の深さの組ごとの誤差 ----------
dbins = [(0, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, 99)]
rowsd = []
for a, b_ in dbins:
    s = (zt >= a) & (zt < b_)
    e = pt[s] - zt[s]
    rowsd.append({"深さ": f"{a}〜{b_} m" if b_ < 99 else f"{a} m〜", "地点の割合": round(float(s.mean()), 3), "MAE": round(float(np.abs(e).mean()), 2),
                  "推定 − 本当 の平均": round(float(e.mean()), 2),
                  "誤差の合計に占める割合": round(float(np.abs(e).sum() / np.abs(pt - zt).sum()), 3)})
N["本当の深さの組ごと"] = rowsd
deep = zt >= 30
N["30 m より深い地点の誤差を全体の MAE にそろえたときの全体の MAE の下がり（m）"] = round(float(deep.mean() * (np.abs(pt[deep] - zt[deep]).mean() - np.abs(pt - zt).mean())), 2)
N["5 m より浅い所と 30 m より深い所が誤差の合計に占める割合"] = round(float(np.abs(pt - zt)[(zt < 5) | deep].sum() / np.abs(pt - zt).sum()), 3)
fig, ax = plt.subplots(figsize=(7.0, 3.8))
xs = np.arange(len(rowsd))
ax.bar(xs, [r_["推定 − 本当 の平均"] for r_ in rowsd], color=[ACC if r_["推定 − 本当 の平均"] < -3 else "#9aa4c4" for r_ in rowsd], width=0.62)
for i, r_ in enumerate(rowsd):
    v = r_["推定 − 本当 の平均"]
    ax.text(i, v + (0.5 if v >= 0 else -0.5), f"{v:+.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=10)
    ax.text(i, 7.6, f"{r_['地点の割合']*100:.0f}%", ha="center", fontsize=9, color=MUT)
ax.axhline(0, color=INK, lw=0.8)
ax.set_xticks(xs, [r_["深さ"] for r_ in rowsd])
ax.set_ylim(-17, 9)
ax.set_ylabel("推定 − 本当（m）の平均")
ax.text(-0.45, 8.6, "灰の数字 = 地点の割合", color=MUT, fontsize=9)
save(fig, "f6_bias_by_depth")

# ---------- 図 7：誤差の地図 ----------
per = defaultdict(list)
for p in Pr:
    per[p["site"]].append(p["pred"] - p["z"])
fig, ax = plt.subplots(figsize=(7.2, 6.2))
city_ax(ax)
lon = [float(S[s]["lon"]) for s in per]; lat = [float(S[s]["lat"]) for s in per]
e = np.array([np.mean(v) for v in per.values()])
sc = ax.scatter(lon, lat, s=np.clip(np.abs(e) * 2.2, 4, 60), c=e, cmap="RdBu", vmin=-15, vmax=15, lw=0, zorder=3)
cb = fig.colorbar(sc, ax=ax, shrink=0.6, pad=0.01)
cb.set_label("推定 − 本当（m）。赤 = 浅く推定、青 = 深く推定")
save(fig, "f7_error_map")

# ---------- 支持層の下の柔らかい層 ----------
soft = defaultdict(list)
for p in Pr:
    v = SP.get(p["site"], {}).get("soft_below50", "")
    soft[v].append(abs(p["pred"] - p["z"]))
N["支持層の下に柔らかい層（前の定義で N 値 50 のあと 30 未満）"] = {("あり" if k == "1" else "なし" if k == "0" else "不明"): {"割合": round(len(v) / len(Pr), 3), "MAE": round(float(np.mean(v)), 2)} for k, v in soft.items()}

# ---------- 図 8：重要度（まとまりごと） ----------
imp = R["重要度（gain の割合、場所と工事で分けた全回の合計）"]


def grp(k):
    if k in ("x", "y"):
        return "位置"
    if k.startswith(("z", "d")) and k[1:].isdigit() or k in ("z_mean5", "z_std5", "idw16", "n_500m"):
        return "近い孔の深さと距離"
    if k.startswith(("gs_", "gsh_")):
        return "産総研の地層の深さ"
    return "標高と地形"


g = defaultdict(float)
for k, v in imp.items():
    g[grp(k)] += v
N["重要度（まとまり）"] = {k: round(v, 3) for k, v in sorted(g.items(), key=lambda x: -x[1])}
gc = defaultdict(int)
for k in imp:
    gc[grp(k)] += 1
N["列の数（まとまり）"] = dict(gc)
N["重要度（上位 15）"] = dict(list(imp.items())[:15])
N["特徴の数"] = len(imp)

# ---------- 図 9：距離の帯ごとの MAE と、近い孔どうしの差 ----------
fig, ax = plt.subplots(figsize=(7.0, 3.9))
w_ = 0.26
names = [("nearest", "最寄りの孔の値", "#bbbbbb"), ("idw16", "近い 16 孔の重み付き平均", "#7d8bb8"), ("E38/avg3_xp", "今のモデル", BLUE)]
for j, (k, lab, c) in enumerate(names):
    vals = [tab[k][b_] for b_ in bands]
    ax.bar(np.arange(4) + (j - 1) * w_, vals, width=w_, color=c, label=lab)
    if k == "E38/avg3_xp":
        for i, v in enumerate(vals):
            ax.text(i + (j - 1) * w_, v + 0.12, f"{v:.1f}", ha="center", fontsize=9.5, color=BLUE, fontweight="bold")
ax.set_xticks(np.arange(4), [f"{b_}" for b_ in bands])
ax.set_ylabel("MAE（m）")
ax.set_xlabel("学習に使った一番近い市内の孔までの距離")
ax.legend(frameon=False, fontsize=9, ncol=3, loc="upper left")
ax.set_ylim(0, max(tab["nearest"][b_] for b_ in bands) + 1.6)
save(fig, "f9_bands")

fig, ax = plt.subplots(figsize=(7.0, 3.6))
xs = np.arange(len(pair))
ax.bar(xs, [q["|差| の平均"] for q in pair], color="#9aa4c4", width=0.6, label="別の工事の 2 孔の |深さの差| の平均")
ax.plot(xs, [q["÷√2"] for q in pair], color=ACC, marker="o", lw=1.6, label="÷√2（1 孔のずれの目安）")
for i, q in enumerate(pair):
    ax.text(i, q["|差| の平均"] + 0.15, f"{q['|差| の平均']:.1f}", ha="center", fontsize=9.5)
    ax.text(i, -1.1, f"{q['組の数']:,} 組", ha="center", fontsize=8.5, color=MUT)
ax.set_xticks(xs, [q["帯"] for q in pair])
ax.set_ylim(-1.6, max(q["|差| の平均"] for q in pair) + 1.4)
ax.axhline(0, color=INK, lw=0.6)
ax.set_ylabel("m")
ax.set_xlabel("2 孔の距離")
ax.legend(frameon=False, fontsize=9, loc="upper left")
save(fig, "f10_pair_floor")

# ---------- 80% 区間 ----------
N["80% 区間に入った割合"] = R["成績"]["spatial"]["全体"]["80% 区間に入った割合"]["平均"]
N["80% 区間の幅の中央値（m）"] = round(float(np.median([p["hi"] - p["lo"] for p in Pr])), 2)
N["区で分けた MAE"] = R["成績"]["ward"]["全体"]["MAE"]["平均"]
N["リークの数"] = R["リークの数（全回・全組の合計）"]
(OUT / "numbers.json").write_text(json.dumps(N, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(N, ensure_ascii=False, indent=1))
