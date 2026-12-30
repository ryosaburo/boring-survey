"""発表スライドの図を、保存した表と推定から作る。数字は numbers.json に残す。

使い方: uv run python experiments/reports/slides_fig/make_figs.py
図と、その主張・単位（すべて 1 点 = 1 地点）:
  log.png       例の地点（福岡市オープンデータ c5e1dd9e）の地層と N 値。支持層の深度は 11.0 m
  split.png     学習に使った 1,017 地点とテスト 138 地点は、場所のまとまりで分かれている。深度の分布は似ている
  cv.png        ランダムに分けると答え合わせの地点の隣に学習の地点が残る（1 回目・1 組目の実際の分け方）
  features.png  特徴量の元になる 3 つのデータ（近くの支持層の深度・標高・沖積層の底の深度）
  importance.png LightGBM の分岐での誤差の減り（gain）の割合
  progress.png  特徴量を足したときの MAE（点 = 1 回ごと、棒 = 5 回の平均）
  test.png      テスト 138 地点の本当の深度と推定（点の色 = 80% の幅に入ったか）
  depth.png     テスト 138 地点の、深度の帯ごとの誤差（推定 − 本当）
  shake.png     3 つのモデルの交差検証とテストの MAE
"""
import csv, json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "experiments/lib"), str(ROOT / "experiments/features")]
from common import D, KX, KY, LAT0, LON0, folds, load, wards  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import Feats  # noqa: E402
from runner import Ctx  # noqa: E402
import terrain  # noqa: E402

OUT = ROOT / "data/artifacts/slides_fig"
OUT.mkdir(parents=True, exist_ok=True)
BG, INK, MUTED, TEAL, BLUE, ORANGE, GRAY = "#F8F8F8", "#333333", "#666666", "#3E9288", "#2E5B96", "#E07B39", "#B9BEC3"
plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 13, "figure.facecolor": BG, "axes.facecolor": "white",
                     "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": "#888888",
                     "axes.spines.top": False, "axes.spines.right": False, "axes.unicode_minus": False, "axes.titlesize": 14,
                     "axes.titleweight": "bold", "legend.frameon": False})
NUM = {}


def fig(w, h, *a, **k):
    """w, h はスライド上の px。文字 13 pt = スライドの 26 px"""
    return plt.subplots(*a, figsize=(w / 144, h / 144), layout="constrained", **k)


def save(f, name):
    f.savefig(OUT / name, dpi=216)
    plt.close(f)


def geo(ax, W, xl, yl, sea=True):
    G = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))["features"]
    from shapely.geometry import shape
    for g in G:
        s = shape(g["geometry"])
        for p in getattr(s, "geoms", [s]):
            X = np.array(p.exterior.coords)
            x, y = (X[:, 0] - LON0) * KX, (X[:, 1] - LAT0) * KY
            c = g["properties"].get("city")
            if sea:
                ax.fill(x, y, fc="#F7F5EF" if c else "#ECECEA", ec="none", zorder=0)
            ax.plot(x, y, color="#8A8A8A" if c else "#C8C8C8", lw=0.9 if c else 0.5, zorder=1)
    ax.set(xlim=xl, ylim=yl, xticks=[], yticks=[], aspect="equal")
    if sea:
        ax.set_facecolor("#E4EDF3")
    for s in ax.spines.values():
        s.set_visible(True); s.set_color("#BBBBBB")
    L = 5 if xl[1] - xl[0] > 12 else 1
    x0, y0 = xl[0] + 0.05 * (xl[1] - xl[0]), yl[0] + 0.05 * (yl[1] - yl[0])
    ax.plot([x0, x0 + L], [y0, y0], color=INK, lw=3, zorder=9)
    ax.text(x0 + L / 2, y0 + 0.015 * (yl[1] - yl[0]), f"{L} km", ha="center", va="bottom", fontsize=12, zorder=9)


W = wards()
ALL = load(part="all", target="n50c3")
DEV = load(part="dev", target="n50c3")
TEST = [r for r in csv.DictReader((ROOT / "data/exp/E38/avg3_xp__test/preds.csv").open()) if r["reached"] == "1"]
tid = {r["site"] for r in TEST}
c = Ctx(DEV)
b = np.concatenate([np.array(p.exterior.coords) for _, g in W for p in getattr(g, "geoms", [g])])
XL = ((b[:, 0].min() - LON0) * KX - 0.5, (b[:, 0].max() - LON0) * KX + 0.5)
YL = ((b[:, 1].min() - LAT0) * KY - 0.5, (b[:, 1].max() - LAT0) * KY + 0.5)

# 1. 例の柱状図
e = json.loads((D / "claude_extract/c5e1dd9e.json").read_text(encoding="utf-8"))
f, (a, n) = fig(720, 800, 1, 2, width_ratios=[1, 2.1], sharey=True)
col = {"盛土": "#D9CDB8", "シルト": "#C9D3CF", "砂質粘土": "#A9BDB8", "粘土": "#A9BDB8", "強風化": "#B99C8A", "風化": "#8F7768"}
for l in e["layers"]:
    k = next((v for q, v in col.items() if l["soil"].startswith(q)), "#CCCCCC")
    a.fill_between([0, 1], l["top_m"], l["bottom_m"], color=k, ec=INK, lw=0.8)
for t, y in (("盛土", 3.3), ("砂・粘土", 7.2), ("花崗岩", 12.4)):
    a.text(0.5, y, t, ha="center", va="center", fontsize=14)
a.set(xlim=(0, 1), xticks=[], ylim=(14.9, 0), ylabel="深度（m）", title="地層")
d_, v_ = [s["depth_m"] for s in e["spt"]], [s["n_value"] for s in e["spt"]]
d_ = [x + .28 for x in d_]
n.barh(d_, v_, height=0.55, color=[TEAL if v >= 50 else GRAY for v in v_])
for x, y in zip(v_, d_):
    n.text(x + 1, y, "50 以上" if x >= 50 else str(x), va="center", fontsize=12)
n.axhline(11, color=ORANGE, lw=2.5); n.text(66, 10.92, "支持層の深度 11.0 m", color=ORANGE, ha="right", va="bottom", weight="bold", fontsize=14)
n.axvline(50, color=BLUE, ls="--", lw=1.2)
n.set(xlim=(0, 67), xticks=[0, 10, 20, 30, 40, 50], title="N 値"); n.tick_params(labelleft=False)
save(f, "log.png")

# 2. 学習とテスト
tr = [r for r in DEV if r["reached"]]
te = [r for r in ALL if r["site"] in tid]
NUM["split"] = {"学習": len(tr), "学習（市内）": sum(r["in_city"] for r in tr), "テスト": len(te), "テストの工事": len({r["project"] for r in te}),
                "学習とテストの両方にある工事": len({r["project"] for r in te} & {r["project"] for r in tr}),
                "学習（市内）の深度の中央値": float(np.median([r["z"] for r in tr if r["in_city"]])), "テストの深度の中央値": float(np.median([r["z"] for r in te]))}
from scipy.spatial.distance import cdist  # noqa: E402
dm = cdist([[r["x"], r["y"]] for r in te], [[r["x"], r["y"]] for r in tr]).min(1)
NUM["split"]["テストから学習の最寄りまで中央値 km"] = round(float(np.median(dm)), 3)
f, (a, h) = fig(1696, 720, 1, 2, width_ratios=[1.35, 1])
px = [r["x"] for r in tr]; py = [r["y"] for r in tr]
geo(a, W, (min(XL[0], min(px) - .5), max(XL[1], max(px) + .5)), (min(YL[0], min(py) - .5), max(max(py) + .5, 14)))
a.scatter(px, py, s=16, c=TEAL, alpha=.65, lw=0, label=f"学習 {len(tr):,} 地点", zorder=3)
a.scatter([r["x"] for r in te], [r["y"] for r in te], s=26, c=ORANGE, ec="white", lw=.4, label=f"テスト {len(te)} 地点", zorder=4)
a.legend(loc="upper left", markerscale=1.8, handletextpad=.2); a.set_title("地点の場所")
bins = np.arange(0, 62.5, 2.5)
for q, k, t in (([r["z"] for r in tr if r["in_city"]], TEAL, "学習（福岡市内 590 地点）"), ([r["z"] for r in te], ORANGE, "テスト（138 地点）")):
    h.hist(q, bins, weights=np.full(len(q), 100 / len(q)), histtype="stepfilled", alpha=.28, color=k)
    h.hist(q, bins, weights=np.full(len(q), 100 / len(q)), histtype="step", lw=2, color=k, label=t)
h.set(xlabel="支持層の深度（m）", ylabel="地点の割合（%）", title="支持層の深度の分布", xlim=(0, 60)); h.legend()
save(f, "split.png")

# 3. 交差検証
f, ax = fig(1696, 640, 1, 3, width_ratios=[1, 1, 1])
rng = np.random.default_rng(0); ox, oy = rng.uniform(0, 1, 2)
R = c.reached
# 写す範囲：7 km 四方のうち、市内の工事の数が最も多い所
P_ = c.xy[R & c.in_city]; pj = c.proj[R & c.in_city]
cx, cy = max(((x, y) for x in np.arange(XL[0] + 3.5, XL[1] - 3.5, .5) for y in np.arange(YL[0] + 3.5, YL[1] - 3.5, .5)),
             key=lambda q: len(set(pj[(abs(P_[:, 0] - q[0]) < 3.5) & (abs(P_[:, 1] - q[1]) < 3.5)])))
xl, yl = (cx - 3.5, cx + 3.5), (cy - 3.5, cy + 3.5)
for a, kind, t in ((ax[0], "random", "ランダムに分ける"), (ax[1], "spatial", "工事と 1 km 四方で分ける（採用）")):
    fo = folds(DEV, kind, 0); m = fo == 0
    geo(a, W, xl, yl)
    if kind == "spatial":
        for q in range(-40, 40):
            a.axvline(q - ox, color="#AAB4BC", lw=.7, zorder=1); a.axhline(q - oy, color="#AAB4BC", lw=.7, zorder=1)
    a.scatter(*c.xy[R & ~m].T, s=34, c=GRAY, ec="#777777", lw=.5, zorder=3, label="学習")
    a.scatter(*c.xy[R & m & c.in_city].T, s=40, c=ORANGE, ec="#7A3A10", lw=.5, zorder=4, label="答え合わせ")
    a.set_title(t)
ax[0].legend(loc="lower right", markerscale=1.3, handletextpad=.2, frameon=True, framealpha=.9)
res = lambda q, e="E51_redo_n50c3": json.loads((ROOT / f"experiments/{e}/results/{q}/results.json").read_text())["回ごとの MAE（全体）"]  # noqa: E731
rows = [("ランダム", "nb_t_g_random", "random"), ("工事だけ", "nb_t_g_project", "project"), ("1 km 四方だけ", "nb_t_g_block", "spatial_point"), ("工事と\n1 km 四方", "nb_t_g", "spatial")]
def dots(a, rows, colors, w=.6, off=.12):  # noqa: E302
    for i, ((t, q, s), k) in enumerate(zip(rows, colors)):
        v = list(res(q)[s].values()); mu = float(np.mean(v)); NUM.setdefault("cv", {})[q] = [round(mu, 3), min(v), max(v)]
        a.barh(i, mu, height=w, color=k, zorder=2)
        a.scatter(v, [i] * len(v), s=16, c="white", ec=INK, lw=.9, zorder=3)
        a.text(max(v) + off, i, f"{mu:.2f}", va="center", weight="bold", fontsize=15)
    a.set_yticks(range(len(rows)), [r[0] for r in rows]); a.invert_yaxis(); a.tick_params(axis="y", length=0)
dots(ax[2], rows, [GRAY] * 3 + [TEAL]); ax[2].set(xlim=(0, 5.6), xlabel="平均絶対誤差（m）", title="同じモデルの誤差")
save(f, "cv.png")

# 4. 特徴量の元のデータ
f, ax = fig(1696, 600, 1, 3)
XF = XL
mc = R & c.in_city
for a in ax:
    geo(a, W, XF, (YL[0] + 5, 13), sea=a is not ax[1])
s = ax[0].scatter(*c.xy[mc].T, s=12, c=c.z[mc], cmap="viridis_r", vmin=0, vmax=40, zorder=3, lw=0)
f.colorbar(s, ax=ax[0], orientation="horizontal", shrink=.8, pad=.02, extend="max", label="支持層の深度（m）"); ax[0].set_title("近くのボーリング")
gx, gy = np.meshgrid(np.arange(XL[0], XL[1], .06), np.arange(YL[0], 13, .06))
E = terrain.elev(LAT0 + gy.ravel() / KY, LON0 + gx.ravel() / KX).reshape(gx.shape)
ax[1].set_facecolor("#E4EDF3")
s = ax[1].pcolormesh(gx, gy, np.ma.masked_invalid(E), cmap="YlGn_r", vmin=0, vmax=100, zorder=0, rasterized=True)
f.colorbar(s, ax=ax[1], orientation="horizontal", shrink=.8, pad=.02, extend="max", label="標高（m）", ticks=[0, 25, 50, 75, 100]); ax[1].set_title("地形（5 m 標高）")
g = [r for r in csv.DictReader((ROOT / "data/gsj/strata_2013.csv").open(encoding="utf-8")) if r["沖積層"] and r["elev_top"] and r["沖積層_code"] == "0"]
gz = np.array([float(r["elev_top"]) - float(r["沖積層"]) for r in g]); gp = np.array([[(float(r["lon"]) - LON0) * KX, (float(r["lat"]) - LAT0) * KY] for r in g])
NUM["産総研で沖積層の底が分かるボーリング"] = len(g)
s = ax[2].scatter(*gp.T, s=9, c=gz, cmap="YlOrBr", vmin=0, vmax=20, zorder=3, lw=0)
f.colorbar(s, ax=ax[2], orientation="horizontal", shrink=.8, pad=.02, extend="max", label="沖積層の底の深度（m）"); ax[2].set_title("地層（産総研のボーリング）")
save(f, "features.png")

# 特徴量と深度の順位相関（近くの地点の列は、同じ工事を除いて作る = 学習の行と同じ）
X, cols = load_extra([D / "terrain_features.csv", D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"], DEV)
F = Feats(c, X, cols, (), {}); idx = np.where(R)[0]; M = F.build(idx, idx, True); q = c.in_city[idx]
NUM["順位相関（学習の市内 590 地点）"] = {k: round(float(spearmanr(M[q, i], c.z[idx][q], nan_policy="omit")[0]), 2) for i, k in enumerate(F.names) if len(set(M[q, i][np.isfinite(M[q, i])])) > 1}
lf = {k: [int((M[q, i] == 1).sum()), round(float(np.median(c.z[idx][q][M[q, i] == 1])), 1)] for i, k in enumerate(F.names) if k.startswith("lf") and (M[q, i] == 1).sum() >= 5}
NUM["地形分類ごとの地点数と深度の中央値"] = lf
NUM["項目の数"] = len(F.names)

# 5. 重要度（E51 で保存した gain の割合。工事と 1 km 四方・5 回 × 5 組の合計）
imp = json.loads((ROOT / "experiments/E51_redo_n50c3/results/nb_t_g/results.json").read_text())["重要度（gain の割合、場所と工事で分けた全回の合計）"]
NB = {"x", "y", "z_mean5", "z_std5", "idw16", "n_500m"} | {f"{a}{i}" for a in "zd" for i in range(1, 6)}
grp = lambda k: "近くのボーリング" if k in NB else "地層" if k.startswith("gs") else "地形"  # noqa: E731
gc_ = {"近くのボーリング": TEAL, "地形": BLUE, "地層": ORANGE}
JA = {"z_mean5": "近い 5 地点の深度の平均", "idw16": "近い 16 地点の深度の距離重み付き平均", "mean_500": "半径 500 m の平均標高", "mean_100": "半径 100 m の平均標高",
      "z1": "一番近い地点の深度", "gsh_suzaki_depth": "須崎層の底の深度（地表を基準）", "rel_500": "半径 500 m の平均標高との差", "rel_100": "半径 100 m の平均標高との差",
      "z2": "2 番目に近い地点の深度", "mean_1000": "半径 1 km の平均標高", "std_500": "半径 500 m の標高のばらつき", "nodata_1000": "半径 1 km の標高の無い所（海など）の割合"}
top = sorted(imp, key=imp.get, reverse=True)[:12]
NUM["重要度の合計"] = {g_: round(sum(v for k, v in imp.items() if grp(k) == g_), 3) for g_ in gc_}
f, (a, h) = fig(1696, 700, 1, 2, width_ratios=[2.6, 1])
a.barh(range(12), [100 * imp[k] for k in top], color=[gc_[grp(k)] for k in top], height=.68)
for i, k in enumerate(top):
    a.text(100 * imp[k] + .25, i, f"{100 * imp[k]:.1f}", va="center", fontsize=13)
a.set_yticks(range(12), [JA[k] for k in top]); a.invert_yaxis(); a.tick_params(axis="y", length=0)
a.set(xlabel="重要度（%）", title="上位 12 項目", xlim=(0, 23))
h.bar(range(3), [100 * NUM["重要度の合計"][k] for k in gc_], color=list(gc_.values()), width=.65)
for i, k in enumerate(gc_):
    h.text(i, 100 * NUM["重要度の合計"][k] + 1, f"{100 * NUM['重要度の合計'][k]:.0f}%", ha="center", weight="bold", fontsize=16)
h.set_xticks(range(3), ["近くの\n地点\n16 項目", "地形\n31 項目", "地層\n21 項目"]); h.set(ylabel="重要度の合計（%）", title="まとまりごと", ylim=(0, 72))
save(f, "importance.png")

# 6. 推移
f, a = fig(1696, 700)
rows = [("全体の中央値", "median_city", "spatial"), ("クリギング（市内の地点）", "kriging_city", "spatial"), ("クリギング（周りの地点も）", "kriging_all", "spatial"),
        ("LightGBM：近くのボーリング", "nb", "spatial"), ("＋ 地形", "nb_t", "spatial"), ("＋ 地層", "nb_t_g", "spatial")]
dots(a, rows, [GRAY] * 3 + [TEAL] * 3)
a.set(xlabel="平均絶対誤差（m）", xlim=(0, 8)); a.axhline(2.5, color="#AAAAAA", lw=1, ls=":")
save(f, "progress.png")

# 7. テスト
z, pr, lo, hi = (np.array([float(r[k]) for r in TEST]) for k in ("z", "pred", "lo", "hi"))
er = pr - z; inn = (z >= lo) & (z <= hi)
NUM["test"] = {"n": len(z), "MAE": round(float(np.abs(er).mean()), 3), "中央値": round(float(np.median(np.abs(er))), 2), "幅に入った": round(float(inn.mean()), 3), "5 m 以内": round(float((np.abs(er) <= 5).mean()), 3)}
f, a = fig(800, 780)
L_ = 45
a.fill_between([0, L_], [-5, L_ - 5], [5, L_ + 5], color="#E3E9F2", zorder=0, label="誤差 5 m 以内")
a.plot([0, L_], [0, L_], color=INK, lw=1.2, zorder=1)
a.vlines(z, lo, hi, color="#C9CDD1", lw=.7, zorder=1)
a.scatter(z[inn], pr[inn], s=30, c=TEAL, ec="white", lw=.5, zorder=3, label=f"80% の幅に入った（{inn.sum()}）")
a.scatter(z[~inn], pr[~inn], s=30, c=ORANGE, ec="white", lw=.5, zorder=3, label=f"入らなかった（{(~inn).sum()}）")
NUM["test"]["図の外"] = int(((z > L_) | (pr > L_)).sum())
a.set(xlim=(0, L_), ylim=(0, L_), aspect="equal", xlabel="本当の深度（m）", ylabel="推定（m）"); a.legend(loc="upper left", frameon=True, framealpha=.9, fontsize=12)
save(f, "test.png")

# 8. 深度の帯ごと
f, a = fig(1040, 720)
bd = [(0, 5, "5 m 未満"), (5, 15, "5〜15 m"), (15, 30, "15〜30 m"), (30, 999, "30 m 以上")]
rng = np.random.default_rng(1); NUM["depth"] = {}
for i, (l, u, t) in enumerate(bd):
    m = (z >= l) & (z < u); v = er[m]
    NUM["depth"][t] = [int(m.sum()), round(float(np.abs(v).mean()), 2), round(float(v.mean()), 2)]
    if m.sum() >= 10:
        a.boxplot(v, positions=[i], widths=.55, showfliers=False, patch_artist=True, boxprops=dict(fc="#DCEBE8", ec=TEAL), medianprops=dict(color=TEAL, lw=2.5), whiskerprops=dict(color=TEAL), capprops=dict(color=TEAL))
    a.scatter(i + rng.uniform(-.17, .17, m.sum()), v, s=20, c=INK, alpha=.55, lw=0, zorder=3)
a.axhline(0, color=ORANGE, lw=1.6)
a.set_xticks(range(4), [f"{t}\n（{NUM['depth'][t][0]} 地点）" for *_, t in bd]); a.set(xlabel="本当の深度", ylabel="推定 − 本当（m）", xlim=(-.5, 3.5))
a.text(3.45, .4, "深めに推定 ↑", ha="right", va="bottom", color=ORANGE, fontsize=12); a.text(3.45, -.4, "浅めに推定 ↓", ha="right", va="top", color=ORANGE, fontsize=12)
save(f, "depth.png")

# 9. 交差検証とテスト。テストの差の 95% 区間は工事で復元抽出
proj = {r["site"]: r["project"] for r in ALL}
def tp(q):  # noqa: E302
    return {r["site"]: abs(float(r["pred"]) - float(r["z"])) for r in csv.DictReader((ROOT / f"data/exp/{q}__test/preds.csv").open()) if r["reached"] == "1"}
A0 = tp("E38/avg3_xp"); f, a = fig(960, 640); NUM["shake"] = {}
def cvm(q):  # noqa: E302
    P = [r for r in csv.DictReader((ROOT / f"data/exp/{q}/preds.csv").open()) if r["split"] == "spatial" and r["reached"] == "1"]
    return float(np.mean([abs(float(r["pred"]) - float(r["z"])) for r in P])), len({r["site"] for r in P})
for q, t, k in (("E38/avg3_xp", "採用した LightGBM", TEAL), ("E42/all_iv", "深度の差を学ぶモデル", ORANGE), ("E47/mix_sp", "その改良", BLUE)):
    T_ = tp(q); cv_, n_ = cvm(q); te_ = float(np.mean(list(T_.values()))); NUM["shake"][q] = {"CV": round(cv_, 3), "CV の地点": n_, "テスト": round(te_, 3)}
    if q != "E38/avg3_xp":
        ps = sorted({proj[s_] for s_ in T_}); by = {p_: [T_[s_] - A0[s_] for s_ in T_ if proj[s_] == p_] for p_ in ps}; rg = np.random.default_rng(0)
        bs = [np.mean(sum((by[ps[j]] for j in rg.integers(0, len(ps), len(ps))), [])) for _ in range(5000)]
        NUM["shake"][q]["テストの差（採用との）と 95% 区間"] = [round(te_ - NUM["shake"]["E38/avg3_xp"]["テスト"], 3)] + [round(float(x), 2) for x in np.percentile(bs, [2.5, 97.5])]
    a.plot([0, 1], [cv_, te_], "-o", color=k, lw=2.5, ms=9)
    a.text(-.04, cv_, f"{t}  {cv_:.2f}", ha="right", va="center", color=k, weight="bold", fontsize=14); a.text(1.04, te_, f"{te_:.2f}", va="center", color=k, weight="bold", fontsize=14)
a.set(xlim=(-1.0, 1.25), ylabel="平均絶対誤差（m）", ylim=(3.75, 4.35)); a.set_xticks([0, 1], ["交差検証", "テスト"])
save(f, "shake.png")

(Path(__file__).parent / "numbers.json").write_text(json.dumps(NUM, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(NUM, ensure_ascii=False))

# 柱状図 PDF の実物（個人名のある上の欄を除き、地層〜N 値の欄だけを切り出す）
from PIL import Image  # noqa: E402
im = Image.open(D / "page_img/c5e1dd9e-1.png").convert("L"); k = im.height / 1500
im.crop([round(v * k) for v in (33, 464, 800, 1214)]).resize((1534, 1500), Image.LANCZOS).save(OUT / "pdf.png", optimize=True)
