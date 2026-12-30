"""E60：近い孔との差を学ぶペアのモデル（E47/mix_sp と同じ作り）を今の表・同じ組で回し、TabPFN・深さごとの確率との平均に足すと下がるか（2026-12-26）。
使い方: GBM_JOBS=2 uv run python experiments/E60_blend3/run.py SEED [ward] → data/exp/E60/pair_<乱数>.csv"""
import importlib.util, sys, time
from pathlib import Path
import numpy as np, pandas as pd
E = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(E / "lib"), str(E / "E39_change_feats")]
import common  # noqa: E402
from runner import Ctx  # noqa: E402
sp = importlib.util.spec_from_file_location("e41", E / "E41_pairwise/run.py"); e41 = importlib.util.module_from_spec(sp); sp.loader.exec_module(e41)
s = int(sys.argv[1]); kind = "ward" if "ward" in sys.argv else "spatial"; t0 = time.time()
rows, X, cols, is_w, is_f, aux = e41.setup(); c = Ctx(rows); P = [e41.pair_model(X, cols, aux), e41.pair_model(X, cols, aux, tgt="log", nl=7, ne=800)]; f = common.folds(rows, kind, s); L = []
for k in range(common.SPLITS[kind]["n_fold"]):
    tr, te = np.where((f != k) & c.reached)[0], np.where((f == k) & c.in_city & ~c.flag)[0]; assert not set(c.proj[tr]) & set(c.proj[te])
    p = np.mean([m(c, tr[~is_f[tr]], te)["pred"] for m in P], 0); L += [(s, k, c.site[i], c.proj[i], c.z[i], int(c.reached[i]), p[j]) for j, i in enumerate(te)]
d = pd.DataFrame(L, columns=["seed", "fold", "site", "project", "z", "reached", "pred"]); d.to_csv(common.PRED_DIR / f"E60/pair{'' if kind == 'spatial' else '_ward'}_{s}.csv", index=False); d = d[d.reached == 1]
print("pair", kind, s, "MAE", round((d.pred - d.z).abs().mean(), 3), f"{time.time() - t0:.0f} 秒", flush=True)
