"""アプリの「1 本目の結果を入れる」の式の係数と幅を決める（交差検証 E56/depth と E58/p2 の平均、福岡市内の dev、支持層 n50c3）。
式: 直した推定 = (1 − w) × モデルの推定 + w × 1 本目の深さ。モデルの推定は 2 本目の位置の値（アプリは 250 m の格子の 1 点を使う）。
組: 同じ工事の、位置が 10〜100 m 離れた 2 本（両向き）。重み: 工事ごとに合計 1。
w: 0〜1 を 0.05 刻み。工事を 1 つ抜いて残りで w を選び、抜いた工事で測る（選んだデータで測らない）。
幅: 誤差の絶対値の重み付き 80% 点（同じく、抜いた残りで決めた幅に入った割合も数える）。
使い方: uv run python experiments/reports/test_check/first_hole_app.py"""
import collections, csv, json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R / "lib"))
from common import load  # noqa: E402
P = collections.defaultdict(list)
for n in ("E56/depth", "E58/p2"):
    for s in range(5):
        for r in csv.DictReader((R.parent / f"data/exp/{n}_{s}.csv").open(encoding="utf-8")):
            if r["reached"] == "1": P[r["site"]].append(float(r["pred"]))
G = collections.defaultdict(list)
for r in load(target="n50c3"):
    if r["reached"] and r["site"] in P: G[r["project"]].append((r["x"], r["y"], r["z"], float(np.mean(P[r["site"]]))))
T = []  # 工事ごとの (1 本目の深さ, モデル, 本当)
for g in G.values():
    t = [(a[2], b[3], b[2]) for a in g for b in g if a is not b and 10 <= np.hypot(a[0] - b[0], a[1] - b[1]) * 1000 < 100]
    if t: T.append(np.array(t))
W = np.arange(0, 1.01, 0.05); err = lambda t, w: np.abs((1 - w) * t[:, 1] + w * t[:, 0] - t[:, 2])
M = np.array([[err(t, w).mean() for w in W] for t in T])


def q80(ts, w):
    e = np.concatenate([err(t, w) for t in ts]); c = np.concatenate([np.full(len(t), 1 / len(t)) for t in ts]); o = np.argsort(e)
    return float(e[o][np.searchsorted(np.cumsum(c[o]) / c.sum(), 0.8)])


loo, ins, ws = [], [], []
for k, t in enumerate(T):
    rest = [i for i in range(len(T)) if i != k]; w = W[M[rest].mean(0).argmin()]; ws.append(round(float(w), 2))
    loo.append(err(t, w).mean()); ins.append((err(t, w) <= q80([T[i] for i in rest], w)).mean())
w = float(W[M.mean(0).argmin()])
out = {"定義": __doc__, "工事": len(T), "MAE モデルだけ": round(M[:, 0].mean(), 2), "MAE 1 本目をそのまま": round(M[:, -1].mean(), 2),
       "全部で選んだ w": round(w, 2), "MAE 全部で選んだ w": round(M.mean(0).min(), 2), "MAE 抜いて選んだ w": round(float(np.mean(loo)), 2),
       "抜いて選んだ w の数": dict(collections.Counter(map(str, ws))), "80% の幅 ±m": round(q80(T, w), 2), "抜いて決めた幅に入った割合": round(float(np.mean(ins)), 3),
       "モデルだけの 80% の幅 ±m": round(q80(T, 0), 2)}
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print({k: v for k, v in out.items() if k != "定義"})
