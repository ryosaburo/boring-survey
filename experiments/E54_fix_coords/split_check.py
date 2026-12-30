"""交差検証の MAE は、組分けの引き方だけでどれだけ動くか。直す前の表・元の組分けの関数のまま、乱数だけを変える。
seed 0・1 は E51/nb_t_g と同じ値になるはず（作りの確かめ）。5〜12 は新しい引き方。使い方: GBM_JOBS=2 uv run python experiments/E54_fix_coords/split_check.py SEED"""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
OLD = common.D / "_before_decimal_20261225"; common.D = OLD
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import Ctx  # noqa: E402
s = int(sys.argv[1]); rows = common.load(target="n50c3"); c = Ctx(rows)
X, cols = load_extra([OLD / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv")], rows)
m = gbm2_model(X, cols); f = common.folds(rows, "spatial", s); e, n = [], []
for k in range(5):
    tr, te = np.where((f != k) & c.reached)[0], np.where((f == k) & c.in_city & ~c.flag)[0]; c.train_all = np.where(f != k)[0]
    o = m(c, tr, te); r = c.reached[te]; q = np.abs(o["pred"] - c.z[te])[r]; e += list(q); n.append((int(r.sum()), round(float(q.mean()), 2)))
out = Path(__file__).parent / "results/split_check"; out.mkdir(parents=True, exist_ok=True)
json.dump({"seed": s, "MAE": round(float(np.mean(e)), 3), "組ごと（地点, MAE）": n}, open(out / f"{s}.json", "w"), ensure_ascii=False); print(s, round(float(np.mean(e)), 3), n)
