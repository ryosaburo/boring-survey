"""E59：TabPFN（E56/depth）に、学習の孔・特徴を足すと誤差は下がるか（2026-12-26）。組分け・答え合わせは E55/base と同じ。
f ＋標高のずれのある孔、w ＋広い範囲の KuniJiban、fw 両方、g 特徴に近い孔の標高の引き継ぎ・向き・平面の延長・同じ地形・届かなかった孔（gbm2 の elevadj, dir, trend, samelf, cens）、fg f と g。
使い方: CUDA_VISIBLE_DEVICES=1 <tabpfn_env の python> experiments/E59_tab_more/run.py f 0-4 [ward] → data/exp/E59/"""
import csv, os, sys, time
os.environ.update(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4", TABPFN_DISABLE_TELEMETRY="1", HF_HUB_OFFLINE="1", DO_NOT_TRACK="1")
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common, gbm2, wide  # noqa: E402
from runner import Ctx  # noqa: E402
from tabpfn import TabPFNRegressor  # noqa: E402
CK = str(common.ROOT / "data/exp/tabpfn_env/ckpt/tabpfn-v2-regressor.ckpt"); D = common.D
name, (a, b) = sys.argv[1], map(int, sys.argv[2].split("-")); kind = "ward" if "ward" in sys.argv else "spatial"; t0 = time.time()
rows = common.load(flag="train", target="n50c3") + wide.load_wide(target="n50c3")
fs = [D / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv")]
X, cols = wide.load_extra_wide(fs, rows); Xd, _ = wide.load_extra_wide([fs[0], D / "gsj_features_r20_dem.csv", fs[2]], rows)
w = np.array([r["site"].startswith("kuniw_") for r in rows]); g = np.array([bool(r["flag"]) for r in rows]) & ~w; X[g] = Xd[g]
c = Ctx(rows); use = np.ones(len(rows), bool)
if "f" not in name: use &= ~g
if "w" not in name: use &= ~w
G, aux = (), {}
if "g" in name:
    G = ("elevadj", "dir", "samelf", "cens", "trend"); lfc = [i for i, n in enumerate(cols) if n.startswith("lf_")]
    aux = {"dem": np.where(np.isfinite(c.dem), c.dem, c.elev), "lf": X[:, lfc].argmax(1)}
F = gbm2.Feats(c, X, cols, G, aux)
for s in range(a, b + 1):
    f = common.folds(rows, kind, s); L = []
    for k in range(common.SPLITS[kind]["n_fold"]):
        tr, te = np.where((f != k) & c.reached & use)[0], np.where((f == k) & c.in_city & ~c.flag)[0]; ce = np.where((f != k) & ~c.reached & use)[0]
        assert not set(c.proj[tr]) & set(c.proj[te])
        m = TabPFNRegressor(model_path=CK, device="cuda", n_estimators=8, random_state=0, ignore_pretraining_limits=True).fit(F.build(tr, tr, True, ce), c.z[tr])
        q = np.maximum(np.array(m.predict(F.build(tr, te, False, ce), output_type="quantiles", quantiles=[.1, .5, .9])), 0)
        L += [(s, k, c.site[i], c.proj[i], c.z[i], int(c.reached[i]), q[1][j], q[0][j], q[2][j]) for j, i in enumerate(te)]
    d = pd.DataFrame(L, columns=["seed", "fold", "site", "project", "z", "reached", "pred", "lo", "hi"]); d.to_csv(common.PRED_DIR / f"E59/{name}{'' if kind == 'spatial' else '_' + kind}_{s}.csv", index=False); d = d[d.reached == 1]
    print(name, kind, s, len(tr), "孔 MAE", round((d.pred - d.z).abs().mean(), 3), "80%", round(((d.z >= d.lo) & (d.z <= d.hi)).mean(), 3), f"{time.time() - t0:.0f} 秒", flush=True)
