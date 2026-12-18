"""E41：近い孔との「深さの差」を学ぶペアのモデル（基準 E38/avg3_xp、支持層 = n50c3）。

考え方: 推定したい地点 t と近い孔 j の組ごとに、z_t − z_j を LightGBM で推定し、z_j + 差 を近い 5 孔で距離の逆数の重みで平均する。
        地点そのものの深さではなく、孔どうしの違い（標高・地形・産総研の地層の差）から差を学ぶので、近い孔の平均の外にも出られる。
組の作り方（リークを避ける決まりは gbm2 と同じ）:
  学習の組: 学習の地点 i ごとに、学習の地点で支持層に届いた孔のうち、i と別の工事の近い 5 孔 j。目的の値 z_i − z_j。
  答え合わせ: 答え合わせの地点 t ごとに、学習の地点の近い 5 孔（同じ工事の孔は組の規則で学習に入らない）。
組の特徴: 距離、東西・南北の差、z_j、5 m 標高の差（t − j）、地点 t の特徴（地形・産総研の 52 列＋近い孔の 14 列）、
          地形・産総研の 52 列の差（t − j）。
パラメータ: 葉 15、木 400、l1、学習率 0.03（gbm2 の候補でよく選ばれた組。内側の交差検証は省いた）。
80% 区間: 学習の組の残差（外していない）では狭すぎるので、gbm2 の区間を使う run（pair_avg）以外は lo = hi = 推定（区間は評価しない）。
run:
  pair      ペアのモデルだけ（学習の地点は E38/avg3_xp の (3) と同じ：市内・周り・広い範囲）
  pair_avg  ペアのモデルと E38/avg3_xp の推定の平均（区間は avg3 のもの）
  k3・k8・k12  学習と推定で使う近い孔の数（既定 5）
  kt10      学習は近い 10 孔、推定は 5 孔
  median    5 孔の推定を中央値で合わせる
  nl31・nl7 葉の数（nl7 は木 800）
  seed5     乱数を変えた 5 つの木の平均
  all・city 学習の地点：標高のずれの孔も入れる / 市内と周りだけ（既定は広い範囲も入れ、標高のずれは入れない）
"""
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
from scipy.spatial.distance import cdist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E39_change_feats"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm2 import BASE, Feats, gbm2_model  # noqa: E402
from run import FILES, FILES_DEM, SPLITS, T, aux_of  # noqa: E402
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E38/avg3_xp"}
KP = 5


def pair_model(X, cols, aux, kt=KP, kp=KP, nl=15, ne=400, comb="idw", seeds=1, nb=(), tgt="depth", sel="near", cand=20):
    """E43 の追加: nb に "prof" を入れると、近い孔 j の N 値の形（spt_profile.csv の 12 列）と j の n50・(z_j − n50_j) を組の特徴に足す
    （j は学習の孔なので、その値を使ってよい）。tgt="elev": 支持層の標高（5 m 標高 − 深さ）の差を学び、深さに戻す。"""
    """kt: 学習で使う近い孔の数、kp: 推定で使う近い孔の数、comb: "idw"（距離の逆数の重み）か "median"、seeds: 乱数を変えた木の数（平均）。"""
    def build(c, pool, target, same_out, F, KP):
        d = cdist(c.xy[target], c.xy[pool])
        if same_out:
            d[c.proj[target][:, None] == c.proj[pool][None, :]] = np.inf
        if sel == "near":
            o = np.argsort(d, 1)[:, :KP]
        else:  # E45: 近い cand 孔の中から、距離の順位と 5 m 標高の差の順位の和が小さい孔（sim）/ 近い半分＋標高の近い半分（mix）
            oc = np.argsort(d, 1)[:, :cand]
            dc = np.take_along_axis(d, oc, 1)
            de = np.abs(aux["dem"][target][:, None] - aux["dem"][pool[oc]])
            de = np.where(np.isfinite(de), de, 1e9) + np.where(np.isfinite(dc), 0, 1e12)
            if sel == "sim":
                sc = np.argsort(np.argsort(dc, 1), 1) + np.argsort(np.argsort(de, 1), 1)
                o = np.take_along_axis(oc, np.argsort(sc, 1, kind="stable")[:, :KP], 1)
            else:
                h = KP // 2 + KP % 2
                near = oc[:, :h]
                rest_e = np.where(np.arange(cand)[None, :] < h, np.inf, de)
                o = np.hstack([near, np.take_along_axis(oc, np.argsort(rest_e, 1)[:, :KP - h], 1)])
        js = pool[o]
        dd = np.take_along_axis(d, o, 1)
        Ft = F.build(pool, target, same_out)  # 地点 t の特徴（近い孔の 14 列＋地形・産総研）
        rows = []
        for k in range(KP):
            j = js[:, k]
            parts_ = [dd[:, k:k + 1], c.xy[target] - c.xy[j], c.z[j][:, None], (aux["dem"][target] - aux["dem"][j])[:, None], Ft, X[target] - X[j]]
            if "prof" in nb:
                parts_ += [aux["prof"][j], aux["n50"][j][:, None], (c.z[j] - aux["n50"][j])[:, None]]
            rows.append(np.hstack(parts_))
        return np.stack(rows, 1), js, dd  # (行, 5, 列)

    def model(c, tr, te):
        F = Feats(c, X, cols, (), aux)
        P, js, dd = build(c, tr, tr, True, F, kt)
        ok = np.isfinite(dd)
        dem = aux["dem"]
        if tgt == "elev":
            y = (dem[tr][:, None] - c.z[tr][:, None]) - (dem[js] - c.z[js])
            ok &= np.isfinite(y)
        elif tgt == "log":  # E46: log(1 + 深さ) の差を学ぶ
            y = np.log1p(np.maximum(c.z[tr], 0))[:, None] - np.log1p(np.maximum(c.z[js], 0))
        else:
            y = c.z[tr][:, None] - c.z[js]
        Pt, jt, dt = build(c, tr, te, False, F, kp)
        delta = np.zeros((len(te), kp))
        models = []
        for s_ in range(seeds):
            m = lgb.LGBMRegressor(num_leaves=nl, n_estimators=ne, objective="l1", learning_rate=0.03, min_child_samples=20, colsample_bytree=0.8,
                                  **dict(BASE, random_state=s_)).fit(P[ok], y[ok])
            models.append(m)
            delta += m.predict(Pt.reshape(-1, Pt.shape[2])).reshape(len(te), kp) / seeds
        if tgt == "log":
            est = np.expm1(np.log1p(np.maximum(c.z[jt], 0)) + delta)
        else:
            est = c.z[jt] + delta if tgt != "elev" else dem[te][:, None] - ((dem[jt] - c.z[jt]) + delta)
        est = np.where(np.isfinite(est), est, c.z[jt] + 0.0)
        if comb == "median":
            pred = np.maximum(np.median(est, 1), 0)
        else:
            w = 1 / np.maximum(dt, 1e-3)
            pred = np.maximum((est * w).sum(1) / w.sum(1), 0)
        sp = np.std(np.log1p(np.maximum(est, 0)), 1)  # 5 孔の推定のばらつき（E44 の区間で使う）
        # est・jt・dt・models・n_pairs は説明のページ（experiments/reports/model_pair）が使う。runner は読まない
        return {"pred": pred, "lo": pred, "hi": pred, "spread": sp, "est": est, "jt": jt, "dt": dt, "models": models, "n_pairs": int(ok.sum())}
    return model


def setup():
    rows = load(flag="train", target=T) + load_wide(target=T)
    X, cols = load_extra_wide(FILES, rows)
    Xd, _ = load_extra_wide(FILES_DEM, rows)
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    return rows, X, cols, is_w, is_f, aux_of(rows)


def pair(name="pair", train="noflag", **kw):
    rows, X, cols, is_w, is_f, aux = setup()
    pm = pair_model(X, cols, aux, **kw)
    keep = {"noflag": ~is_f, "all": np.ones(len(rows), bool), "city": ~is_f & ~is_w}[train]
    run("E41", name, lambda c, tr, te: pm(c, tr[keep[tr]], te), SPLITS, "all", dict(CFG, モデル="ペア（差を学ぶ）", 学習の地点=train, **{k: str(v) for k, v in kw.items()}),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


def pair_avg():
    rows, X, cols, is_w, is_f, aux = setup()
    pm = pair_model(X, cols, aux)
    inner = gbm2_model(X, cols)
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        a = np.mean([o["pred"] for o in outs], 0)
        p = pm(c, tr[parts[2][tr]], te)["pred"]
        return {"pred": (a + p) / 2, "lo": np.mean([o["lo"] for o in outs], 0), "hi": np.mean([o["hi"] for o in outs], 0)}
    run("E41", "pair_avg", model, SPLITS, "all", dict(CFG, モデル="ペアと avg3 の平均"),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {"pair": pair, "pair_avg": pair_avg,
        "k3": lambda: pair("k3", kt=3, kp=3), "k8": lambda: pair("k8", kt=8, kp=8), "k12": lambda: pair("k12", kt=12, kp=12),
        "kt10": lambda: pair("kt10", kt=10, kp=5), "median": lambda: pair("median", comb="median"),
        "nl31": lambda: pair("nl31", nl=31), "nl7": lambda: pair("nl7", nl=7, ne=800), "seed5": lambda: pair("seed5", seeds=5),
        "all": lambda: pair("all", train="all"), "city": lambda: pair("city", train="city")}

if __name__ == "__main__":
    main(RUNS)
