"""E57：「この深さで支持層が始まる確率」を深さごとに学ぶと、誤差は下がるか（2026-12-26）。
1 地点を 1 m ごとの行に開き、支持層がまだ出ていない深さで「次の 1 m で始まる」を LightGBM の 2 値の分類で学ぶ（離散時間の生存時間の分析）。
届かなかった孔は、掘った深さまで「始まらなかった」行として学習に入る（下限を深さとして学ばせた E18 とは違い、値を偽らない）。
行の特徴 = 地点の 68 項目 ＋ 深さ ＋ 深さと近い孔の深さの差（z1〜z3・平均・idw16・産総研の 5 面）＋ 近い 16 孔のうち、その深さまでに始まった割合（距離の重み）。
推定 = 生存率が 0.5 になる深さ、80% 区間 = 0.9 と 0.1 になる深さ。組分け・答え合わせは E55/base と同じ。パラメータは 1 通りに決めておく（結果で選ばない）。
版: haz 届いた孔だけ、haz_c 届かなかった孔も。使い方: GBM_JOBS=3 uv run python experiments/E57_hazard/run.py haz_c SEED"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
from scipy.spatial.distance import cdist
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common, gbm2  # noqa: E402
from gbm import load_extra  # noqa: E402
from runner import Ctx  # noqa: E402
H = 60


def expand(c, F, X, idx, pool, same_out):
    n = len(idx); d = cdist(c.xy[idx], c.xy[pool])
    if same_out: d[c.proj[idx][:, None] == c.proj[pool][None, :]] = np.inf
    o = np.argsort(d, 1, kind="stable")[:, :16]; w = 1 / np.maximum(np.take_along_axis(d, o, 1), .03); w /= w.sum(1, keepdims=True); zk = c.z[pool[o]]
    ref = [j for j, m in enumerate(F.names) if m in ("z1", "z2", "z3", "z_mean5", "idw16") or (m.startswith(("gs_", "gsh_")) and m.endswith("_depth"))]
    t = np.arange(H); A = np.repeat(X, H, 0); T = np.tile(t, n)[:, None]
    cdf = np.stack([(w * (zk <= u + 1)).sum(1) for u in t], 1).reshape(-1, 1); pdf = np.stack([(w * ((zk > u) & (zk <= u + 1))).sum(1) for u in t], 1).reshape(-1, 1)
    return np.hstack([A, T, T - A[:, ref], cdf, pdf]).astype(np.float32)


def main(name, s, n_bag=2, kind="spatial", shuffle=False):
    rows = common.load(target="n50c3"); c = Ctx(rows); L = []; t0 = time.time()
    X, cols = load_extra([common.D / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv")], rows); F = gbm2.Feats(c, X, cols, (), {})
    f = common.folds(rows, kind, s); tag = name + ("" if kind == "spatial" else "_" + kind) + ("_shuf" if shuffle else "")
    if shuffle:  # 確かめ：学習の側の答えだけを地点どうしで入れ替える（組ごとに）
        z0 = c.z.copy()
    for k in range(common.SPLITS[kind]["n_fold"]):
        tr = np.where((f != k) & c.reached)[0]; te = np.where((f == k) & c.in_city & ~c.flag)[0]
        if shuffle: c.z = z0.copy(); c.z[tr] = np.random.default_rng(k).permutation(z0[tr])
        assert not set(c.proj[tr]) & set(c.proj[te])
        a = np.where(f != k)[0] if name == "haz_c" else tr
        E = expand(c, F, F.build(tr, a, True), a, tr, True); t = np.tile(np.arange(H), len(a)); z = np.repeat(c.z[a], H); r = np.repeat(c.reached[a], H)
        keep = np.where(r, t < z, t + 1 <= z); y = (r & (z > t) & (z <= t + 1)).astype(int)
        P = expand(c, F, F.build(tr, te, False), te, tr, False); h = 0
        for b in range(n_bag):
            m = lgb.LGBMClassifier(n_estimators=300, learning_rate=.03, num_leaves=15, min_child_samples=60, colsample_bytree=.5, subsample=.8, subsample_freq=1, reg_lambda=5, random_state=b, verbose=-1, n_jobs=gbm2.BASE["n_jobs"]).fit(E[keep], y[keep])
            h = h + m.predict_proba(P)[:, 1] / n_bag
        S = np.cumprod(1 - h.reshape(len(te), H), 1); S = np.hstack([np.ones((len(te), 1)), S])
        q = lambda p: np.array([np.interp(-p, -u, np.arange(H + 1)) for u in S])
        p5, lo, hi = q(.5), q(.9), q(.1)
        L += [(s, k, c.site[i], c.proj[i], c.z[i], int(c.reached[i]), p5[j], lo[j], hi[j]) for j, i in enumerate(te)]
    d = pd.DataFrame(L, columns=["seed", "fold", "site", "project", "z", "reached", "pred", "lo", "hi"]); d.to_csv(common.PRED_DIR / f"E57/{tag}_{s}.csv", index=False); d = d[d.reached == 1]
    print(tag, s, "MAE", round((d.pred - d.z).abs().mean(), 3), "80%", round(((d.z >= d.lo) & (d.z <= d.hi)).mean(), 3), f"{time.time() - t0:.0f} 秒", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), kind="ward" if "ward" in sys.argv else "spatial", shuffle="shuf" in sys.argv)
