"""E58：深さごとの確率のモデル（E57/haz_c）で、学習の孔の集め方を変えて平均する（採用中の「3 つの平均」と同じ 3 組）。
p1 市内と周り、p2 ＋標高のずれのある孔、p3 ＋広い範囲の KuniJiban。生存率の曲線を保存し、平均は後で作る（blend）。
old を付けると、座標を直す前の表で回す（採用中のモデルの保存した推定 E50/with と同じ組・同じ地点になる）。
使い方: GBM_JOBS=2 uv run python experiments/E58_hazard_avg/run.py SEED [spatial|ward] [old]"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
NEW = common.D; OLDT = "old" in sys.argv
import wide  # noqa: E402
if OLDT:
    common.D = NEW / "_before_decimal_20261225"
import gbm2, hazard  # noqa: E402
from runner import Ctx  # noqa: E402
s = int(sys.argv[1]); kind = "ward" if "ward" in sys.argv else "spatial"; t0 = time.time()
rows = common.load(flag="train", target="n50c3") + wide.load_wide(target="n50c3"); fl = [common.D / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_dem.csv", "gsj_features_r20_hdep_xp.csv")]


def table(fs):  # 直す前の表は wide の CSV を持たないので、そちらは今の場所から読む
    import csv
    M, C = [], []
    for p in fs:
        tf = {r["site"]: r for q in (NEW / (p.stem + "_wide.csv"), p if p.exists() else NEW / p.name) for r in csv.DictReader(open(q, encoding="utf-8"))}
        cs = [k for k in next(iter(csv.DictReader(open(NEW / p.name, encoding="utf-8")))) if k != "site"]; C += cs
        M.append(np.array([[float(tf[r["site"]][k]) if tf[r["site"]][k] not in ("", "nan") else np.nan for k in cs] for r in rows]))
    return np.hstack(M), C


X, cols = table([fl[0], fl[1], fl[3]]); Xd, _ = table([fl[0], fl[2], fl[3]]); w = np.array([r["site"].startswith("kuniw_") for r in rows]); g = np.array([bool(r["flag"]) for r in rows]) & ~w; X[g] = Xd[g]
c = Ctx(rows); F = gbm2.Feats(c, X, cols, (), {}); f = common.folds(rows, kind, s); L = []; cur = []
for k in range(common.SPLITS[kind]["n_fold"]):
    a = f != k; te = np.where(~a & c.in_city & ~c.flag)[0]
    if not len(te): continue
    C = [hazard.fit_curve(c, F, np.where(a & c.reached & m)[0], np.where(a & m)[0], te) for m in (~g & ~w, ~w, ~g)]
    cur.append(np.stack(C, 1)); L += [(s, k, c.site[i], c.proj[i], c.z[i], int(c.reached[i])) for i in te]
C = np.concatenate(cur).astype(np.float32); d = pd.DataFrame(L, columns=["seed", "fold", "site", "project", "z", "reached"]); tag = ("" if kind == "spatial" else "_" + kind) + ("_old" if OLDT else "")
out = common.PRED_DIR / "E58"; np.save(out / f"curve{tag}_{s}.npy", C)
for n, S in (("p1", C[:, 0]), ("p2", C[:, 1]), ("p3", C[:, 2]), ("avg3", C.mean(1))):
    d["pred"], d["lo"], d["hi"] = (hazard.quant(S, p) for p in (.5, .9, .1)); d.to_csv(out / f"{n}{tag}_{s}.csv", index=False); q = d[d.reached == 1]
    print(f"{n}{tag}", s, "MAE", round((q.pred - q.z).abs().mean(), 3), f"{time.time() - t0:.0f} 秒", flush=True)
