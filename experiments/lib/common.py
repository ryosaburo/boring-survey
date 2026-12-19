"""すべての実験で共通に使う：学習用の表の読み込み、交差検証の分け方、距離の帯、成績の数え方。

定義（docs/experiment_plan.md の「評価のしかた」）:
  使う地点   data/derived/sites.csv の use=1。EXCLUDE_FLAG_ELEV=True のときは flag_elev=1（孔口標高と DEM の差が
             5 m 以上）も外す（2026-12-13 ユーザーの指示「一旦それは外して進めてみて」）。
  目的の値   n50_depth_m（N 値 50 以上が初めて出た試験の深度、m）。
             支持層に届いた地点（n50_reached=1）だけを学習と誤差の計算に使う。
             届かなかった地点は答え合わせの側にだけ置き、「推定が下限（掘った深さ）より浅くなった割合」を数える。
分け方（SPLITS）:
  spatial    1 km 四方のブロックに分け、ブロックを 5 組に分ける（ブロックの起点と組の割り当ては乱数）。
             起点を変えて 5 回繰り返す（seed 0〜4）。同じ工事（project）の孔は、その工事の最初の孔が入る
             ブロックの組にまとめる（まとめる前は答え合わせの地点の 34.9% に同じ工事の孔が学習側にあった）。主の指標。
  spatial_point 上から工事のまとめを外したもの（比べるためだけ）。
  random     地点をランダムに 5 組に分ける。5 回繰り返す。
  ward       福岡市の 7 区で分ける（1 区を答え合わせ、ほかを学習。繰り返しは 1 回）。地点の区は区の境界
             （data/derived/base_fukuoka.geojson）に入るかで決め、同じ工事は最初の孔の区にまとめる。区に入らない
             工事（周りの市町・区の境界の外）は組 -1 とし、いつも学習の側に置く（2026-12-13 追加）。
  holdout    テスト用の地点（experiments/lib/holdout.py）。BS_TEST=1 のときだけ使い、学習 = dev、答え合わせ = test。
  答え合わせ 福岡市内の地点（in_city=1）だけ。周りの市町の地点は組の割り当てを同じ規則で受け、
             自分の組が答え合わせの回には学習からも外す。
  リークの数 毎回、答え合わせの地点のうち「同じ工事の孔が学習の側にある」数と「50 m 以内に学習の孔がある」数を
             数えて残す（leak_stats）。前者は 0 でなければならない。
  距離の帯   答え合わせの地点から、その回の学習に使った「福岡市内の、届いた地点」の中で一番近いものまでの距離
             （dmin_city_km。周りの市町の地点を足しても帯が動かないように）。0〜250 m、250〜500 m、500 m〜1 km、1 km より遠い。
  成績       MAE（m）、RMSE（m）、80% 区間に本当の値が入った割合、届かなかった地点で推定が下限より浅い割合。
"""
import csv
import json
import math
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data" / "derived"
EXP = ROOT / "experiments"
PRED_DIR = ROOT / "data" / "exp"  # 地点ごとの推定（大きいのでコミットしない）
KX = 111.32 * math.cos(math.radians(33.6))  # km / 度（経度）
KY = 110.95
LAT0, LON0 = 33.6, 130.4
EXCLUDE_FLAG_ELEV = True
SPT_ALT = {}
BANDS = [(0, 0.25, "0〜250 m"), (0.25, 0.5, "250〜500 m"), (0.5, 1.0, "500 m〜1 km"), (1.0, 1e9, "1 km より遠い")]
SPLITS = {"spatial": {"reps": 5, "n_fold": 5}, "spatial_point": {"reps": 5, "n_fold": 5},
          "random": {"reps": 5, "n_fold": 5}, "project": {"reps": 5, "n_fold": 5}, "ward": {"reps": 1, "n_fold": 7}, "holdout": {"reps": 1, "n_fold": 1}}
N_FOLD, N_REP = 5, 5


def xy_of(lon, lat):
    return (np.asarray(lon, float) - LON0) * KX, (np.asarray(lat, float) - LAT0) * KY


def wards():
    G = json.loads((D / "base_fukuoka.geojson").read_text(encoding="utf-8"))
    from shapely.geometry import shape
    return [(f["properties"]["name"], shape(f["geometry"])) for f in G["features"] if f["properties"].get("city")]


def holdout_part():
    """experiments/lib/holdout_sites.csv（holdout.py が 1 回だけ作る）の site → dev / test。"""
    return {r["site"]: r["part"] for r in csv.DictReader((EXP / "lib" / "holdout_sites.csv").open(encoding="utf-8"))}


def test_mode():
    """環境変数 BS_TEST=1 のときだけ、テスト用の地点を読み込み、学習 = dev・答え合わせ = test で 1 回だけ回す。"""
    return os.environ.get("BS_TEST") == "1"


def load(part=None, target="n50", flag="exclude"):
    """target="n50"（既定、sites.csv の n50_depth_m）か、spt_depths.csv の別の定義（"n50c3" など）。
    flag="exclude"（既定）: 標高のずれ（flag_elev=1）の地点を除く。flag="train": 学習にだけ入れる（r["flag"]=True。
    答え合わせには入れず、組は folds が後から割り当てるので、ほかの地点の組は exclude のときと同じ）。
    part="dev"（既定）: テスト用の地点を除く。part="all": dev と test の両方（テストを回すときだけ）。
    既定は BS_TEST=1 なら all、それ以外は dev。E00〜E10 の結果は、テスト用の地点を分ける前（全地点）の値である。"""
    from shapely.geometry import Point
    part = part or ("all" if test_mode() else "dev")
    rows = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["use"] == "1"]
    if EXCLUDE_FLAG_ELEV and flag == "exclude":
        rows = [r for r in rows if r["flag_elev"] != "1"]
    for r in rows:
        r["flag"] = r["flag_elev"] == "1"
    global SPT_ALT
    if target != "n50":
        SPT_ALT = {x["site"]: x for x in csv.DictReader((D / "spt_depths.csv").open(encoding="utf-8"))}
    H = holdout_part()
    missing = [r["site"] for r in rows if r["site"] not in H]
    assert not missing, f"holdout_sites.csv に無い地点がある（{len(missing)} 件、例 {missing[:3]}）"
    for r in rows:
        r["part"] = H[r["site"]]
    if part == "dev":
        rows = [r for r in rows if r["part"] == "dev"]
    W = wards()
    for r in rows:
        r["x"] = (float(r["lon"]) - LON0) * KX
        r["y"] = (float(r["lat"]) - LAT0) * KY
        r["z"] = float(r["n50_depth_m"])
        r["reached"] = r["n50_reached"] == "1"
        if target != "n50":
            # 別の定義の支持層の深さ（experiments/features/spt_depths.py の列）。届かなければ下限として一番深い試験の深度
            v = SPT_ALT[r["site"]]
            r["reached"] = v[target + "_depth"] != ""
            r["z"] = float(v[target + "_depth"]) if r["reached"] else max(float(v["max_spt_m"] or 0), float(r["n50_depth_m"]))
        r["in_city"] = r.get("in_city", "1") == "1"
        pt = Point(float(r["lon"]), float(r["lat"]))
        r["ward"] = next((i for i, (_, g) in enumerate(W) if g.contains(pt)), -1)
    return rows


def leak_stats(rows, f, k, train_mask):
    """答え合わせの組 k について、同じ工事の孔が学習にある数と、50 m 以内に学習の孔がある数。"""
    from scipy.spatial.distance import cdist
    te = [i for i in range(len(rows)) if f[i] == k and rows[i]["in_city"] and not rows[i].get("flag")]
    tr = np.where(train_mask)[0]
    proj_tr = {rows[i]["project"] for i in tr}
    xy = np.array([[r["x"], r["y"]] for r in rows])
    d = cdist(xy[te], xy[tr]).min(1) if len(te) and len(tr) else np.array([])
    return {"n_test": len(te), "same_project": sum(rows[i]["project"] in proj_tr for i in te), "within_50m": int((d < 0.05).sum())}


def folds(rows, kind, seed):
    """各地点の組の番号を返す（ward では区に入らない工事は -1）。
    r["flag"] の地点（学習にだけ入れる地点）は、ほかの地点だけで組を決めたあとに割り当てる（ほかの地点の組を変えないため）：
    同じ工事の地点があればその組、無ければ同じブロック（ward では同じ区）の組、どれも無ければ -1（いつも学習の側）。"""
    if any(r.get("flag") for r in rows):
        base = [r for r in rows if not r.get("flag")]
        fb = folds(base, kind, seed)
        byp = {}
        for r, g in zip(base, fb):
            byp.setdefault(r["project"], g)
        if kind in ("spatial", "spatial_point"):
            rng = np.random.default_rng(seed)
            ox, oy = rng.uniform(0, 1, 2)
            byb = {}
            for r, g in zip(base, fb):
                byb.setdefault((math.floor(r["x"] + ox), math.floor(r["y"] + oy)), g)
            other = lambda r: byb.get((math.floor(r["x"] + ox), math.floor(r["y"] + oy)), -1)  # noqa: E731
        elif kind == "ward":
            other = lambda r: r["ward"]  # noqa: E731
        elif kind == "holdout":
            other = lambda r: 0 if r["part"] == "test" else 1  # noqa: E731
        else:
            other = lambda r: -1  # noqa: E731
        it = iter(fb)
        return np.array([byp.get(r["project"], other(r)) if r.get("flag") else next(it) for r in rows])
    if kind == "holdout":  # 組 0 = テスト用の地点（答え合わせ）、組 1 = dev（学習）
        return np.array([0 if r["part"] == "test" else 1 for r in rows])
    if kind == "ward":
        first = {}
        for r in rows:
            first.setdefault(r["project"], r["ward"])
        return np.array([first[r["project"]] for r in rows])
    rng = np.random.default_rng(seed)
    if kind == "random":
        f = np.arange(len(rows)) % N_FOLD
        rng.shuffle(f)
        return f
    if kind == "project":  # 工事でまとめてランダムに組に分ける（ブロックは使わない。E35）
        ps = sorted({r["project"] for r in rows})
        m = dict(zip(ps, rng.permutation(len(ps)) % N_FOLD))
        return np.array([m[r["project"]] for r in rows])
    ox, oy = rng.uniform(0, 1, 2)
    keys = [(math.floor(r["x"] + ox), math.floor(r["y"] + oy)) for r in rows]
    blocks = sorted(set(keys))
    assign = rng.permutation(len(blocks)) % N_FOLD
    m = dict(zip(blocks, assign))
    f = np.array([m[k] for k in keys])
    if kind == "spatial":
        first = {}
        for i, r in enumerate(rows):
            first.setdefault(r["project"], f[i])
        f = np.array([first[r["project"]] for r in rows])
    return f


def band_of(d):
    for lo, hi, name in BANDS:
        if lo <= d < hi:
            return name
    return BANDS[-1][2]


def summarize(preds):
    """preds: dict のリスト（z, pred, lo, hi, reached, band）。帯ごとと全体の成績を返す。"""
    out = {}
    for name in ["全体"] + [b[2] for b in BANDS]:
        p = [q for q in preds if name == "全体" or q["band"] == name]
        r = [q for q in p if q["reached"]]
        c = [q for q in p if not q["reached"]]
        e = np.array([q["pred"] - q["z"] for q in r])
        out[name] = {
            "答え合わせの数（届いた）": len(r),
            "MAE": round(float(np.mean(np.abs(e))), 3) if len(r) else None,
            "RMSE": round(float(np.sqrt(np.mean(e ** 2))), 3) if len(r) else None,
            "80% 区間に入った割合": round(float(np.mean([q["lo"] <= q["z"] <= q["hi"] for q in r])), 3) if len(r) else None,
            "届かなかった数": len(c),
            "届かなかった地点で下限より浅い割合": round(float(np.mean([q["pred"] < q["z"] for q in c])), 3) if c else None,
        }
    return out


def aggregate(per_seed):
    """回ごとの summarize を、平均と標準偏差にまとめる。"""
    seeds = list(per_seed.values())
    agg = {}
    for band in seeds[0]:
        agg[band] = {}
        for metric in seeds[0][band]:
            vals = [s[band][metric] for s in seeds if s[band][metric] is not None]
            agg[band][metric] = {"平均": round(float(np.mean(vals)), 3), "標準偏差": round(float(np.std(vals)), 3)} if vals else None
    return agg


def city_grid(step_km=0.25):
    """地図用の格子の点：福岡市の 7 区のどれかに入る、step_km 間隔の点（x, y は LAT0・LON0 からの km）。
    返り値は (lat, lon, ward の番号) の配列。地図のページ（experiments/reports/predict_map.py）とタイルの取得で使う。"""
    from shapely.geometry import Point
    from shapely.ops import unary_union
    W = wards()
    city = unary_union([g for _, g in W])
    lon0, lat0, lon1, lat1 = city.bounds
    x0, y0 = xy_of(lon0, lat0)
    x1, y1 = xy_of(lon1, lat1)
    xs = np.arange(np.floor(x0 / step_km) * step_km, x1 + step_km, step_km)
    ys = np.arange(np.floor(y0 / step_km) * step_km, y1 + step_km, step_km)
    out = []
    for y in ys:
        for x in xs:
            lon, lat = LON0 + x / KX, LAT0 + y / KY
            pt = Point(lon, lat)
            if not city.contains(pt):
                continue
            out.append((lat, lon, next(i for i, (_, g) in enumerate(W) if g.contains(pt) or g.touches(pt))))
    return np.array(out)
