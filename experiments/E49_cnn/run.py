"""E49：地形の画像を CNN で読むと、支持層の深さ（特に浅い地点）の推定が上がるか。

背景: 浅い地点の外れの多くは「近い孔は深いのに、丘の上やふもとで岩が浅い」地点だった（experiments/reports/shallow_map/）。
      手で作った細かい地形（E48 の fine）は spatial で浅い地点の AP を上げたが、区では上げなかった。
      空中写真を DINOv2 で列にした E37 は採用しなかった。標高の画像を CNN で学ぶのは初めて。
入力の画像: 地点を中心に 64×64、32 m 間隔（約 2 km 四方）の 5 m 標高（dem5a）。チャンネルは
      (標高 − 中心の標高)/30、標高/100、標高の無い所（海など）の印。標高の無い所は 0。画像は答えを使わない。
      地形分類・地質の画像は、点ごとの引き方が遅いので入れていない。
近い孔の数（組ごとに作る）: 学習の組の届いた孔のうち同じ工事を除いた近い 5 孔の log(1+深さ) の平均と距離の逆数の重みの平均、
      一番近い孔の log(1+距離 km)、5 孔の log 深さの標準偏差、中心の標高/100。
モデル: 小さい CNN（畳み込み 4 段 16-32-64-64、全体の平均）＋数の列 → 2 つの出力（log(1+深さ) と 5 m 未満の確率）。
      Huber ＋ 2 値の交差エントロピー、AdamW、30 エポック、8 通りの回転・反転で増やす。パラメータは固定（調整なし）。
run:
  img     画像だけ（数の列は中心の標高だけ）
  nb      数の列だけ（画像を 0 にした同じ網。画像が足すものを見る比べ）
  cnn     画像＋数の列
  blend   0.5 × E38/avg3_xp の推定 ＋ 0.5 × cnn の推定（重みは固定、当てはめない）
学習 = 答え合わせの組以外の届いた地点（福岡市・周り・標高のずれ・広い範囲。E38/avg3_xp と同じ行）。
答え合わせ = 組の福岡市内（dev）の届いた地点。組は common.folds（E38 と同じ）。
指標: MAE（m）、浅い地点（5 m 未満）の AUC・AP・同数の拾い率（E48 と同じ定義）、5 m 未満の偏り。
使い方: uv run python experiments/E49_cnn/run.py [--only img,cnn] [--epochs 30]
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from scipy.spatial.distance import cdist
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/lib"))
sys.path.insert(0, str(ROOT / "experiments/features"))
from common import D, SPLITS, folds, load  # noqa: E402
from runner import Ctx  # noqa: E402
from terrain import KX, KY, elev  # noqa: E402
from wide import load_wide  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
PATCH = D / "dem_patch64.npz"
N, STEP = 64, 0.032
TH = 5.0
torch.set_num_threads(16)


def patches(rows):
    if PATCH.exists():
        z = np.load(PATCH, allow_pickle=False)
        if list(z["site"]) == [r["site"] for r in rows]:
            return z["img"]
    g = (np.arange(N) - (N - 1) / 2) * STEP
    dx, dy = np.meshgrid(g, -g)
    out = np.full((len(rows), N, N), np.nan, np.float32)
    t0 = time.time()
    for i, r in enumerate(rows):
        if not r.get("lat"):
            continue
        la, lo = float(r["lat"]), float(r["lon"])
        out[i] = elev((la + dy / KY).ravel(), (lo + dx / KX).ravel()).reshape(N, N)
        if i % 500 == 0:
            print("patch", i, len(rows), f"{time.time() - t0:.0f}s", flush=True)
    np.savez_compressed(PATCH, img=out, site=np.array([r["site"] for r in rows]))
    return out


def to_input(P):
    c = P[:, N // 2, N // 2]
    c = np.where(np.isfinite(c), c, np.nanmedian(P.reshape(len(P), -1), 1))
    nan = ~np.isfinite(P) | (P < -50)
    rel = np.where(nan, 0, (P - c[:, None, None]) / 30)
    ab = np.where(nan, 0, P / 100)
    X = np.stack([rel, ab, nan.astype(np.float32)], 1).astype(np.float32)
    ok = nan.mean((1, 2)) < 0.5
    return X, np.nan_to_num(c / 100), ok


def nb_feats(c, pool, target, same_out):
    xy, lz = c.xy, np.log1p(np.where(c.reached, c.z, np.nan))
    d = cdist(xy[target], xy[pool])
    if same_out:
        d[c.proj[target][:, None] == c.proj[pool][None, :]] = np.inf
    o = np.argsort(d, 1)[:, :5]
    dd = np.take_along_axis(d, o, 1); zz = lz[pool][o]
    w = 1 / np.maximum(dd, 0.05)
    return np.stack([zz.mean(1), (w * zz).sum(1) / w.sum(1), np.log1p(dd[:, 0]), zz.std(1)], 1).astype(np.float32)


class Net(nn.Module):
    def __init__(self, n_scalar):
        super().__init__()
        ch = [3, 16, 32, 64, 64]
        layers = []
        for a, b in zip(ch[:-1], ch[1:]):
            layers += [nn.Conv2d(a, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU(), nn.Conv2d(b, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU(), nn.MaxPool2d(2)]
        self.cnn = nn.Sequential(*layers, nn.AdaptiveAvgPool2d(1), nn.Flatten())
        self.head = nn.Sequential(nn.Linear(64 + n_scalar, 64), nn.ReLU(), nn.Dropout(0.2), nn.Linear(64, 2))

    def forward(self, img, s):
        return self.head(torch.cat([self.cnn(img), s], 1))


def aug(x):
    k = np.random.randint(4)
    x = torch.rot90(x, k, (2, 3))
    return torch.flip(x, (3,)) if np.random.rand() < 0.5 else x


def train_predict(Xi, S, y, ytr_idx, te_idx, seed, epochs, use_img=True):
    torch.manual_seed(seed); np.random.seed(seed)
    Xi = torch.from_numpy(Xi if use_img else np.zeros_like(Xi))
    mu, sd = S[ytr_idx].mean(0), S[ytr_idx].std(0) + 1e-6
    St = torch.from_numpy(((S - mu) / sd).astype(np.float32))
    ly = torch.from_numpy(np.log1p(y).astype(np.float32)); sh = torch.from_numpy((y < TH).astype(np.float32))
    net = Net(S.shape[1]); opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=epochs * (len(ytr_idx) // 64 + 1))
    pw = torch.tensor(float((sh[ytr_idx] == 0).sum() / max(sh[ytr_idx].sum(), 1)) ** 0.5)
    for _ in range(epochs):
        net.train()
        perm = np.random.permutation(ytr_idx)
        for b in range(0, len(perm), 64):
            ix = torch.from_numpy(perm[b:b + 64])
            if len(ix) < 2:
                continue
            o = net(aug(Xi[ix]), St[ix])
            loss = nn.functional.huber_loss(o[:, 0], ly[ix], delta=0.5) + 0.3 * nn.functional.binary_cross_entropy_with_logits(o[:, 1], sh[ix], pos_weight=pw)
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    net.eval(); outs = []
    with torch.no_grad():
        te = torch.from_numpy(te_idx)
        for k in range(4):  # 回転 4 通りの平均
            outs.append(net(torch.rot90(Xi[te], k, (2, 3)), St[te]).numpy())
    o = np.mean(outs, 0)
    return np.expm1(o[:, 0]), 1 / (1 + np.exp(-o[:, 1]))


def metrics(y, pred, score, seeds):
    sh = (y < TH).astype(int)
    out = {"MAE": round(float(np.abs(pred - y).mean()), 3), "MAE（回ごと）": [round(float(np.abs(pred - y)[seeds == s].mean()), 3) for s in sorted(set(seeds))],
           "5 m 未満の偏り": round(float((pred - y)[sh == 1].mean()), 2), "推定 < 5 m の数": int((pred < 5).sum()),
           "AUC": round(float(roc_auc_score(sh, score)), 3), "AP": round(float(average_precision_score(sh, score)), 3)}
    rec = []
    for s in sorted(set(seeds)):
        m = seeds == s; k = int(sh[m].sum()); top = np.argsort(-score[m])[:k]; rec.append(sh[m][top].mean())
    out["同数の拾い率"] = round(float(np.mean(rec)), 3)
    for b, (lo, hi) in {"<5": (0, 5), "5–15": (5, 15), "15–30": (15, 30), "≥30": (30, 1e9)}.items():
        m = (y >= lo) & (y < hi)
        out[f"MAE {b}"] = round(float(np.abs(pred - y)[m].mean()), 2) if m.any() else None
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default="img,nb,cnn"); ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--splits", default="spatial,ward"); a = ap.parse_args()
    runs = a.only.split(",")
    rows = load(flag="train", target="n50c3") + load_wide(target="n50c3")
    c = Ctx(rows)
    Xi, cen, ok = to_input(patches(rows))
    print("行", len(rows), "画像のある行", int(ok.sum()), "届いた行", int(c.reached.sum()), flush=True)
    reg = {}
    # 基準：E38/avg3_xp と同じ作りを、今の表と同じ組で回したもの（2026-12-22。位置を足した孔が E38 の推定に無いため）
    for r in csv.DictReader((D.parent / "exp/E50/with/preds.csv").open(encoding="utf-8")):
        reg[(r["split"], int(r["seed"]), r["site"])] = float(r["pred"])
    OUT.mkdir(exist_ok=True)
    res = json.loads((OUT / "summary.json").read_text(encoding="utf-8")) if (OUT / "summary.json").exists() else {}
    for split in a.splits.split(","):
        P = {k: [] for k in runs}; PS = {k: [] for k in runs}; Y, SEED, REG, SITE = [], [], [], []
        for seed in range(SPLITS[split]["reps"]):
            f = folds(rows, split, seed)
            for k in range(SPLITS[split]["n_fold"]):
                pool = np.where((f != k) & c.reached)[0]
                tr = pool[ok[pool]]
                te = np.where((f == k) & c.in_city & ~c.flag & c.reached)[0]
                if len(te) == 0:
                    continue
                t0 = time.time()
                idx = np.concatenate([tr, te])
                S = np.zeros((len(rows), 5), np.float32)
                S[tr, :4] = nb_feats(c, pool, tr, True); S[te, :4] = nb_feats(c, pool, te, False)
                S[:, 4] = cen
                Y += list(c.z[te]); SEED += [seed] * len(te); SITE += [c.site[i] for i in te]
                REG += [reg.get((split, seed, c.site[i]), np.nan) for i in te]
                for name in runs:
                    cols = [4] if name == "img" else [0, 1, 2, 3, 4]
                    p, ps = train_predict(Xi, S[:, cols], c.z, tr, te, seed * 100 + k, a.epochs, use_img=name != "nb")
                    P[name] += list(p); PS[name] += list(ps)
                print(split, seed, k, len(tr), len(te), f"{time.time() - t0:.0f}s", {n: round(float(np.abs(np.array(P[n][-len(te):]) - c.z[te]).mean()), 2) for n in runs}, flush=True)
        Y, SEED, REG = np.array(Y), np.array(SEED), np.array(REG)
        keep = ~np.isnan(REG)
        print(split, "基準の推定が無い行", int((~keep).sum()), flush=True)
        Y, SEED, REG, SITE = Y[keep], SEED[keep], REG[keep], [s_ for s_, k_ in zip(SITE, keep) if k_]
        P = {n: list(np.array(v)[keep]) for n, v in P.items()}; PS = {n: list(np.array(v)[keep]) for n, v in PS.items()}
        res[split] = {"E38/avg3_xp（E50/with）": metrics(Y, REG, -REG, SEED)}
        for name in runs:
            res[split][name] = metrics(Y, np.array(P[name]), np.array(PS[name]), SEED)
        if "cnn" in runs:
            b = 0.5 * REG + 0.5 * np.array(P["cnn"])
            res[split]["blend"] = metrics(Y, b, -b, SEED)
            res[split]["blend"]["AUC・AP は cnn の確率で"] = {k: res[split]["cnn"][k] for k in ("AUC", "AP", "同数の拾い率")}
            d = [np.abs(b - Y)[SEED == s].mean() - np.abs(REG - Y)[SEED == s].mean() for s in sorted(set(SEED))]
            res[split]["blend"]["MAE の E38 との差（回ごと）"] = [round(float(x), 3) for x in d]
        with (OUT / f"preds_{split}.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh); w.writerow(["seed", "site", "z", "e38"] + [f"{n}_pred" for n in runs] + [f"{n}_pshallow" for n in runs])
            for i in range(len(Y)):
                w.writerow([SEED[i], SITE[i], Y[i], REG[i]] + [round(P[n][i], 3) for n in runs] + [round(PS[n][i], 4) for n in runs])
        (OUT / "summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(res[split], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
