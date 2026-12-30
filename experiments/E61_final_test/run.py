"""E61：dev で学習し、テスト用の地点を 1 回だけ推定する（決めごとは README）。
使い方: run.py base0|base1|base2|haz|tab → data/exp/E61/<名前>.csv"""
import os, sys, time
os.environ.update(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4", TABPFN_DISABLE_TELEMETRY="1", HF_HUB_OFFLINE="1", DO_NOT_TRACK="1")
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common, gbm2  # noqa: E402
from common import D  # noqa: E402
from runner import Ctx  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402
TF, XP, HD, DEM = (D / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv", "gsj_features_r20_dem.csv"))
name = sys.argv[1]; t0 = time.time(); T = "n50c3"
if name == "tab":
    rows = common.load(part="all", target=T); X, cols = load_extra_wide([TF, XP, HD], rows); g = w = np.zeros(len(rows), bool)
else:
    rows = common.load(part="all", flag="train", target=T) + load_wide(target=T)
    X, cols = load_extra_wide([TF, XP, HD], rows); Xd, _ = load_extra_wide([TF, DEM, HD], rows)
    w = np.array([r["site"].startswith("kuniw_") for r in rows]); g = np.array([bool(r["flag"]) for r in rows]) & ~w; X[g] = Xd[g]
c = Ctx(rows); f = common.folds(rows, "holdout", 0); tr = f == 1; te = np.where((f == 0) & c.in_city & ~c.flag)[0]
assert not set(c.proj[tr]) & set(c.proj[te]) and all(rows[i]["part"] == "test" for i in te) and all(rows[i]["part"] == "dev" for i in np.where(tr)[0])
if name.startswith("base"):  # base0・base1・base2（採用中のモデルの 3 つ。report で平均する）
    o = gbm2.gbm2_model(X, cols)(c, np.where(tr & c.reached & (~g & ~w, ~w, ~g)[int(name[4])])[0], te); pred, lo, hi = o["pred"], o["lo"], o["hi"]
elif name == "haz":
    import hazard
    F = gbm2.Feats(c, X, cols, (), {}); S = hazard.fit_curve(c, F, np.where(tr & c.reached & ~w)[0], np.where(tr & ~w)[0], te)
    pred, lo, hi = (hazard.quant(S, p) for p in (.5, .9, .1))
else:
    from tabpfn import TabPFNRegressor
    F = gbm2.Feats(c, X, cols, (), {}); a = np.where(tr & c.reached)[0]
    m = TabPFNRegressor(model_path=str(common.ROOT / "data/exp/tabpfn_env/ckpt/tabpfn-v2-regressor.ckpt"), device="cuda", n_estimators=8, random_state=0, ignore_pretraining_limits=True).fit(F.build(a, a, True), c.z[a])
    lo, pred, hi = np.maximum(np.array(m.predict(F.build(a, te, False), output_type="main", quantiles=[.1, .5, .9])["quantiles"]), 0)
pd.DataFrame(dict(site=[c.site[i] for i in te], project=c.proj[te], z=c.z[te], reached=c.reached[te].astype(int), pred=pred, lo=lo, hi=hi)).to_csv(common.PRED_DIR / f"E61/{name}.csv", index=False)
print(name, "学習", int((tr & c.reached & ~w).sum()), "推定した地点", len(te), f"{time.time() - t0:.0f} 秒")
