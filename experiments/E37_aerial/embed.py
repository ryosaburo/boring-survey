"""E37：地点と格子のまわりの空中写真を、学習済みの画像のモデル（DINOv2 small）で数値の列にし、主成分に縮める。

使い方: uv run python experiments/E37_aerial/embed.py   （先に fetch.py）
画像: z16 のタイル 3 × 3（768 画素、1 画素 約 2 m）を点を中心に切り出す。
      広い：中心の 512 画素（約 1 km 四方）を 224 画素に縮める。狭い：中心の 224 画素（約 450 m 四方）。
      取れなかったタイル（0 バイト）の画素が 3 割を超える画像は、その時期・大きさの列を空にする。
モデル: facebook/dinov2-small の CLS の 384 列（答えは使わない。学習し直さない）。CPU で回す。
主成分: 時期 × 大きさごとに、福岡市の 250 m の格子の画像だけで主成分を作り（地点の画像は使わない）、16 列に縮める。
      列の名前は img_<時期>_<大きさ>_<番号>。時期は now（今）・1975（1974〜78 年）・1965（1961〜69 年）・1947（1945〜50 年）。
出力: data/derived/img_features.csv（sites.csv の地点）、img_features_wide.csv（sites_wide.csv の地点）、
      data/derived/img_emb.npz（384 列のまま。作り直さずに主成分の数を変えるため）
"""
import csv
import io
import math
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import city_grid  # noqa: E402
from fetch import LAYERS, T, Z, txy  # noqa: E402

ERA = {"seamlessphoto": "now", "gazo1": "1975", "ort_old10": "1965", "ort_USA10": "1947"}
NPC = 16
D = ROOT / "data/derived"


def tile(layer, x, y):
    p = T / layer / str(Z) / str(x) / f"{y}.img"
    if not p.exists() or p.stat().st_size == 0:
        return None
    try:
        return Image.open(io.BytesIO(p.read_bytes())).convert("RGB")
    except Exception:
        return None


def mosaic(layer, lat, lon, cache):
    fx, fy = txy(lat, lon)
    x0, y0 = int(fx), int(fy)
    im = Image.new("RGB", (768, 768))
    miss = np.zeros((768, 768), bool)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            k = (layer, x0 + dx, y0 + dy)
            if k not in cache:
                cache[k] = tile(*k)
            t = cache[k]
            ox, oy = (dx + 1) * 256, (dy + 1) * 256
            if t is None:
                miss[oy:oy + 256, ox:ox + 256] = True
            else:
                im.paste(t, (ox, oy))
    cx, cy = int(256 + (fx - x0) * 256), int(256 + (fy - y0) * 256)
    out = {}
    for name, h in (("1km", 256), ("450m", 112)):
        box = (cx - h, cy - h, cx + h, cy + h)
        m = miss[box[1]:box[3], box[0]:box[2]].mean()
        out[name] = (im.crop(box).resize((224, 224), Image.BILINEAR), m)
    return out


def main():
    from transformers import AutoModel
    torch.set_num_threads(16)
    model = AutoModel.from_pretrained("facebook/dinov2-small").eval()
    mean, std = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225])
    S = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["use"] == "1"]
    Wd = [r for r in csv.DictReader((D / "sites_wide.csv").open(encoding="utf-8")) if r.get("use") == "1"]
    G = city_grid(0.25)
    pts = [(r["site"], float(r["lat"]), float(r["lon"])) for r in S + Wd] + [(f"grid_{i}", a, b) for i, (a, b, _) in enumerate(G)]
    keys = [p[0] for p in pts]
    emb = {}
    for layer in LAYERS:
        cache = {}
        for scale in ("1km", "450m"):
            emb[(layer, scale)] = np.full((len(pts), 384), np.nan, np.float32)
        batch, idx = {"1km": [], "450m": []}, {"1km": [], "450m": []}

        def flush(scale):
            if not batch[scale]:
                return
            a = (np.stack(batch[scale]) / 255.0 - mean) / std
            with torch.no_grad():
                o = model(pixel_values=torch.tensor(a.transpose(0, 3, 1, 2), dtype=torch.float32)).last_hidden_state[:, 0].numpy()
            emb[(layer, scale)][idx[scale]] = o
            batch[scale], idx[scale] = [], []
        for i, (_, lat, lon) in enumerate(pts):
            for scale, (img, m) in mosaic(layer, lat, lon, cache).items():
                if m <= 0.3:
                    batch[scale].append(np.asarray(img, np.float32))
                    idx[scale].append(i)
                    if len(batch[scale]) == 64:
                        flush(scale)
            if i % 2000 == 0:
                print(layer, i, len(pts), flush=True)
        for scale in ("1km", "450m"):
            flush(scale)
    np.savez_compressed(D / "img_emb.npz", keys=np.array(keys), **{f"{ERA[l]}_{s}": v for (l, s), v in emb.items()})
    isg = np.array([k.startswith("grid_") for k in keys])
    cols, feats = [], []
    for (layer, scale), E in emb.items():
        ok = isg & ~np.isnan(E[:, 0])
        mu = E[ok].mean(0)
        u, s, vt = np.linalg.svd(E[ok] - mu, full_matrices=False)
        P = (E - mu) @ vt[:NPC].T
        feats.append(P)
        cols += [f"img_{ERA[layer]}_{scale}_{j}" for j in range(NPC)]
        print(layer, scale, "格子", int(ok.sum()), "地点で空", int(np.isnan(E[~isg, 0]).sum()), "主成分 16 の説明の割合", round(float((s[:NPC] ** 2).sum() / (s ** 2).sum()), 3))
    F = np.hstack(feats)
    sid = {r["site"] for r in S}
    for name, ks in (("img_features.csv", sid), ("img_features_wide.csv", {r["site"] for r in Wd})):
        with (D / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["site"] + cols)
            for i, k in enumerate(keys):
                if k in ks:
                    w.writerow([k] + ["" if np.isnan(v) else round(float(v), 4) for v in F[i]])


if __name__ == "__main__":
    main()
