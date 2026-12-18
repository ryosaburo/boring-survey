"""E42：ペアのモデル（E41）の良かった設定を組み合わせ、80% 区間も付ける（基準 E38/avg3_xp と E41/all、支持層 = n50c3）。

E41 の結果（spatial の MAE）: pair 4.05、all（標高のずれの孔も学習に）3.93、city（市内と周りだけ）3.99、nl7 4.01、median 4.04、seed5 4.04。
  組み合わせは E41 の結果を見てから決めた。テスト用の地点で最後に確かめるまでは、ここでの差は選んだ分だけ良く見える。
80% 区間: 学習の組の中を gbm2.inner_groups（1 km ブロック＋工事で 4 つ）に分けて同じペアのモデルを回し、内側の残差を log(1 + 深さ) で測り、
  学習の地点までの距離の帯（250 m まで・1 km まで・それより遠い）ごとの 10%・90% 点を推定に足す（gbm2 と同じ作り）。
run:
  all_nl7      学習 = 全地点、葉 7・木 800
  all_med      学習 = 全地点、中央値で合わせる
  all_nl7_med  上の 2 つを両方
  avg3p        学習の地点を変えた 3 つのペアのモデル（city・noflag・all）の平均（E38 の avg3 と同じ考え）
  avg3p_nl7    avg3p で葉 7・木 800
  all_iv       all に 80% 区間を付けたもの（MAE は all と同じになるはず。区間の確かめ）
"""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E41_pairwise"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E39_change_feats"))
from cli import main  # noqa: E402
from common import D  # noqa: E402
from gbm2 import inner_groups  # noqa: E402
from runner import run  # noqa: E402

import importlib.util  # noqa: E402
_s = importlib.util.spec_from_file_location("e41", Path(__file__).resolve().parents[1] / "E41_pairwise/run.py")
e41 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(e41)
from run import FILES  # noqa: E402  (E39)

CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E38/avg3_xp・E41/all"}


def with_interval(pm, sets):
    """sets: 学習に使う地点の印のリスト（それぞれでペアのモデルを作って平均）。区間は内側の交差検証の残差から。"""
    def predict(c, tr, te):
        return np.mean([pm(c, tr[s[tr]], te)["pred"] for s in sets], 0)

    def model(c, tr, te):
        pred = predict(c, tr, te)
        g, _ = inner_groups(c.xy, c.proj, tr)
        res, rd = [], []
        for k in range(4):
            itr, ite = tr[g != k], tr[g == k]
            if len(ite) == 0:
                continue
            ite = ite[c.in_city[ite] & ~c.flag[ite]]  # 内側の答え合わせも外側と同じ条件（市内・標高のずれでない）
            if len(ite) == 0:
                continue
            p = predict(c, itr, ite)
            res += list(np.log1p(np.maximum(c.z[ite], 0)) - np.log1p(np.maximum(p, 0)))
            rd += list(cdist(c.xy[ite], c.xy[itr]).min(1))
        res, rd = np.array(res), np.array(rd)
        dte = cdist(c.xy[te], c.xy[tr]).min(1)
        lo, hi = np.empty(len(te)), np.empty(len(te))
        for a_, b_ in zip([0, 0.25, 1.0], [0.25, 1.0, 1e9]):
            r = res[(rd >= a_) & (rd < b_)]
            if len(r) < 30:
                r = res
            q = np.quantile(r, [0.1, 0.9])
            sel = (dte >= a_) & (dte < b_)
            base = np.log1p(np.maximum(pred[sel], 0))
            lo[sel], hi[sel] = np.expm1(base + q[0]), np.expm1(base + q[1])
        return {"pred": pred, "lo": lo, "hi": hi}
    return model


def go(name, trains, photo=False, **kw):
    rows, X, cols, is_w, is_f, aux = e41.setup()
    import importlib.util as iu
    sp = iu.spec_from_file_location("e40", Path(__file__).resolve().parents[1] / "E40_shrink_profile/run.py")
    e40 = iu.module_from_spec(sp)
    sp.loader.exec_module(e40)
    aux["prof"] = e40.prof_of(rows)
    if photo:  # 写真の差 6 列（E39 の photo_s と同じ列）を地点の特徴に足す
        from wide import load_extra_wide
        Xa, ca = load_extra_wide([D / "aerial_change.csv"], rows)
        keep = [i for i, c_ in enumerate(ca) if c_ in ("corr_old", "dedge_old", "dflat_old", "corr_old_100", "flat_now", "edge_now")]
        X, cols = np.hstack([X, Xa[:, keep]]), cols + [ca[i] for i in keep]
    pm = e41.pair_model(X, cols, aux, **kw)
    M = {"noflag": ~is_f, "all": np.ones(len(rows), bool), "city": ~is_f & ~is_w}
    run(name.split("/")[0] if "/" in name else "E42", name.split("/")[-1], with_interval(pm, [M[t] for t in trains]), e41.SPLITS, "all",
        dict(CFG, モデル="ペア（差を学ぶ）", 学習の地点=trains, **{k: str(v) for k, v in kw.items()}),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {
    "all_nl7": lambda: go("all_nl7", ["all"], nl=7, ne=800),
    "all_med": lambda: go("all_med", ["all"], comb="median"),
    "all_nl7_med": lambda: go("all_nl7_med", ["all"], nl=7, ne=800, comb="median"),
    "avg3p": lambda: go("avg3p", ["city", "noflag", "all"]),
    "avg3p_nl7": lambda: go("avg3p_nl7", ["city", "noflag", "all"], nl=7, ne=800),
    "all_iv": lambda: go("all_iv", ["all"]),
    # E43（ペアの組に近い孔の情報を足す。基準 E42/all_iv）
    "E43/prof": lambda: go("E43/prof", ["all"], nb=("prof",)),
    "E43/elev": lambda: go("E43/elev", ["all"], tgt="elev"),
    "E43/photo": lambda: go("E43/photo", ["all"], photo=True),
    "E43/prof_nl7": lambda: go("E43/prof_nl7", ["all"], nb=("prof",), nl=7, ne=800),
    "E43/prof_avg3": lambda: go("E43/prof_avg3", ["city", "noflag", "all"], nb=("prof",), nl=7, ne=800),
    "E43/prof_elev": lambda: go("E43/prof_elev", ["all"], nb=("prof",), tgt="elev"),
}

if __name__ == "__main__":
    main(RUNS)
