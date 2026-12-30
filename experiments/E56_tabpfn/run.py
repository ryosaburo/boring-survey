"""E56：TabPFN v2（小さい表のための事前学習済みモデル、Apache 2.0＋表示の義務）に替えると、誤差は下がるか（2026-12-26）。
特徴（68 項目）・組分け・答え合わせの地点は E55/base と同じ。推定は中央値、80% 区間は 10%・90% 点（内側の校正なし）。
版: depth 深さのまま、log log(1+深さ) を学ぶ。乱数 0〜4 で選び、5〜12 で確かめる。
データは外に送らない（重みを手元に置き、利用の送信も切る）。
使い方: CUDA_VISIBLE_DEVICES=1 data/exp/tabpfn_env/.venv/bin/python experiments/E56_tabpfn/run.py depth 0-4 → data/exp/E56/depth_<乱数>.csv"""
import os, sys, time
os.environ.update(OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4", TABPFN_DISABLE_TELEMETRY="1", HF_HUB_OFFLINE="1", DO_NOT_TRACK="1")
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common, gbm2  # noqa: E402
from gbm import load_extra  # noqa: E402
from runner import Ctx  # noqa: E402
from tabpfn import TabPFNRegressor  # noqa: E402
CK = str(common.ROOT / "data/exp/tabpfn_env/ckpt/tabpfn-v2-regressor.ckpt")


def main(name, a, b, n_est=8, kind="spatial"):
    rows = common.load(target="n50c3"); c = Ctx(rows); log = name.startswith("log"); t0 = time.time()
    X, cols = load_extra([common.D / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv")], rows)
    F = gbm2.Feats(c, X, cols, (), {}); out = common.PRED_DIR / "E56"; out.mkdir(exist_ok=True)
    for s in range(a, b + 1):
        f = common.folds(rows, kind, s); L = []
        for k in range(common.SPLITS[kind]["n_fold"]):
            tr, te = np.where((f != k) & c.reached)[0], np.where((f == k) & c.in_city & ~c.flag)[0]
            assert not set(c.proj[tr]) & set(c.proj[te])
            y = np.log1p(c.z[tr]) if log else c.z[tr]
            m = TabPFNRegressor(model_path=CK, device="cuda", n_estimators=n_est, random_state=0, ignore_pretraining_limits=True).fit(F.build(tr, tr, True), y)
            o = m.predict(F.build(tr, te, False), output_type="main", quantiles=[0.1, 0.5, 0.9]); q = np.array(o["quantiles"]); g = np.expm1 if log else (lambda v: v)
            L += [(s, k, c.site[i], c.proj[i], c.z[i], int(c.reached[i]), *np.maximum([g(q[1][j]), g(q[0][j]), g(q[2][j]), g(o["mean"][j])], 0)) for j, i in enumerate(te)]
        d = pd.DataFrame(L, columns=["seed", "fold", "site", "project", "z", "reached", "pred", "lo", "hi", "mean"]); d.to_csv(out / (f"{name}_{s}.csv" if kind == "spatial" else f"{name}_{kind}_{s}.csv"), index=False); d = d[d.reached == 1]
        print(name, s, "MAE 中央値", round((d.pred - d.z).abs().mean(), 3), "平均", round((d["mean"] - d.z).abs().mean(), 3), "80%", round(((d.z >= d.lo) & (d.z <= d.hi)).mean(), 3), f"{time.time() - t0:.0f} 秒", flush=True)


if __name__ == "__main__":
    a, b = map(int, sys.argv[2].split("-")); main(sys.argv[1], a, b, kind="ward" if "ward" in sys.argv else "spatial")
