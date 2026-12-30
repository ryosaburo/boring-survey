"""E55 の確かめ：E55/run.py で使っていない組分け（乱数 5〜12）で base と wells を同じ組で比べる。1 回 = 1 プロセス。
使い方: GBM_JOBS=2 uv run python experiments/E55_wells/confirm.py SEED base|wells → results/confirm/、data/exp/E55/confirm/"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import Ctx  # noqa: E402
s, n = int(sys.argv[1]), sys.argv[2]; rows = common.load(target="n50c3"); c = Ctx(rows)
X, cols = load_extra([common.D / f for f in ["terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv"] + (["wells_features.csv"] if n == "wells" else [])], rows)
m = gbm2_model(X, cols); KIND = sys.argv[3] if len(sys.argv) > 3 else "spatial"
f = common.folds(rows, KIND, s); L = []
for k in range(common.SPLITS[KIND]["n_fold"]):
    tr, te = np.where((f != k) & c.reached)[0], np.where((f == k) & c.in_city & ~c.flag)[0]; c.train_all = np.where(f != k)[0]
    o = m(c, tr, te); L += [(s, c.site[i], c.proj[i], c.z[i], float(p)) for i, p in zip(te, o["pred"]) if c.reached[i]]
out = common.PRED_DIR / "E55/confirm"; out.mkdir(parents=True, exist_ok=True)
d = pd.DataFrame(L, columns=["seed", "site", "project", "z", "pred"]); d.to_csv(out / (f"{n}_{s}.csv" if KIND == "spatial" else f"{n}_{KIND}_{s}.csv"), index=False); print(s, n, round(float((d.pred - d.z).abs().mean()), 3))
