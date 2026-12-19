"""E44：ペアのモデル（E42/all_iv）の 80% 区間を、区をまるごと伏せたときも 80% に近づける（支持層 = n50c3）。

E42/all_iv の区間は spatial 0.807、区 0.644。区で 1 km より遠い 480 地点が 0.619（区の答え合わせの地点は学習の孔まで中央値 1.9 km、
  内側の交差検証ではそこまで遠い残差がほとんど出ないので、帯で分けても遠い側の幅が足りない）。
推定（MAE）は E42/all_iv と同じ。区間だけを変える。内側の交差検証（gbm2.inner_groups の 4 つ）の log(1 + 深さ) の残差 r から:
run:
  dist     r の 10%・90% 点を log(学習の孔までの距離) の 1 次式で分位点回帰（遠いほど広がる分を外へ伸ばす）
  spread   r を (近い 5 孔の推定のばらつき s + s の中央値) で割り、距離の帯ごとの 10%・90% 点を掛け戻す
  both     r の 10%・90% 点を [log 距離, s] の 1 次式で分位点回帰
  wide     帯ごとの 7.5%・92.5% 点（幅を一様に広げた比べ）
"""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.linear_model import QuantileRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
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

CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E42/all_iv"}
BANDS = [(0, 0.25), (0.25, 1.0), (1.0, 1e9)]


def ld(d):
    return np.log(np.maximum(d, 0.05))


def with_interval(pm, mode):
    def model(c, tr, te):
        out = pm(c, tr, te)
        pred, s_te = out["pred"], out["spread"]
        g, _ = inner_groups(c.xy, c.proj, tr)
        res, rd, rs = [], [], []
        for k in range(4):
            itr, ite = tr[g != k], tr[g == k]
            ite = ite[c.in_city[ite] & ~c.flag[ite]]
            if len(ite) == 0:
                continue
            o = pm(c, itr, ite)
            res += list(np.log1p(np.maximum(c.z[ite], 0)) - np.log1p(np.maximum(o["pred"], 0)))
            rd += list(cdist(c.xy[ite], c.xy[itr]).min(1))
            rs += list(o["spread"])
        res, rd, rs = map(np.array, (res, rd, rs))
        dte = cdist(c.xy[te], c.xy[tr]).min(1)
        base = np.log1p(np.maximum(pred, 0))
        lo, hi = np.empty(len(te)), np.empty(len(te))
        if mode in ("dist", "both"):
            A = np.c_[ld(rd)] if mode == "dist" else np.c_[ld(rd), rs]
            B = np.c_[ld(dte)] if mode == "dist" else np.c_[ld(dte), s_te]
            for q, arr in ((0.1, lo), (0.9, hi)):
                m = QuantileRegressor(quantile=q, alpha=0.0, solver="highs").fit(A, res)
                arr[:] = np.expm1(base + m.predict(B))
            return {"pred": pred, "lo": lo, "hi": hi}
        s0 = np.median(rs)
        for a_, b_ in BANDS:
            sel_r = (rd >= a_) & (rd < b_)
            if sel_r.sum() < 30:
                sel_r = np.ones(len(res), bool)
            sel = (dte >= a_) & (dte < b_)
            if mode == "spread":
                qq = np.quantile(res[sel_r] / (rs[sel_r] + s0), [0.1, 0.9])
                sc = s_te[sel] + s0
                lo[sel], hi[sel] = np.expm1(base[sel] + qq[0] * sc), np.expm1(base[sel] + qq[1] * sc)
            else:
                qq = np.quantile(res[sel_r], [0.075, 0.925])
                lo[sel], hi[sel] = np.expm1(base[sel] + qq[0]), np.expm1(base[sel] + qq[1])
        return {"pred": pred, "lo": lo, "hi": hi}
    return model


def go(mode):
    rows, X, cols, is_w, is_f, aux = e41.setup()
    pm = e41.pair_model(X, cols, aux)
    run("E44", mode, with_interval(pm, mode), e41.SPLITS, "all", dict(CFG, モデル="ペア（差を学ぶ）、学習 = 全地点", 区間=mode),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {m: (lambda m=m: go(m)) for m in ("dist", "spread", "both", "wide")}

if __name__ == "__main__":
    main(RUNS)
