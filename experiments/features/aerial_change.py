"""E39：空中写真の新旧の差を、画像のモデルを使わずに数にする（地面を造り変えた所・昔の水面や田を捉えるため）。

使い方: uv run python experiments/features/aerial_change.py
入力:   data/gsi/tiles/<時期>/16/<x>/<y>.img（E37_aerial/fetch.py が取った 3 × 3 枚。今・1974〜78・1961〜69・1945〜50 年）
        data/derived/sites.csv・sites_wide.csv（use=1）
出力:   data/derived/aerial_change.csv・aerial_change_wide.csv（site と下の列）、aerial_change_summary.json
作り方（地点を中心に、z16 の 3 × 3 枚をつないだ 768 画素四方、1 画素 ≒ 2 m）:
  明るさの違いをそろえるため、時期ごとに 768 画素四方の灰色の画像を平均 0・標準偏差 1 に直してから数える。
  時期ごとの値（半径 r = 300 m の円の中。<e> は now・1975・1965・1947）:
    edge_<e>    傾き（となりの画素との差）の大きさの平均。建物・道路が多いと大きく、水面・田・裸地で小さい
    flat_<e>    8 画素（16 m）の升のうち、中の標準偏差が 0.15 より小さい（平らな面）の割合
  変化（今と古い時期 <e> を比べる）:
    corr_<e>    8 画素の升の平均の明るさで、今と <e> の相関。低いほど土地の見た目が変わった
    dedge_<e>   edge_now − edge_<e>（建て込んだ分）
    dflat_<e>   flat_<e> − flat_now（昔は平らな面だった分）
  一番古い写真との差（1947 が無ければ 1965）: corr_old・dedge_old・dflat_old、近い 100 m の corr_old_100
  写真が 3 割より多く欠ける時期は空（LightGBM は欠けを扱える）。
答えの深さやほかの地点の値は使わないので、交差検証の分け方に関係なく先に作ってよい。
"""
import csv
import io
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data/derived"
T = ROOT / "data/gsi/tiles"
Z = 16
ERA = {"now": "seamlessphoto", "1975": "gazo1", "1965": "ort_old10", "1947": "ort_USA10"}
PX_M = 40075016 * math.cos(math.radians(33.6)) / (2 ** Z * 256)


def txy(lat, lon, z=Z):
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n


def tile(layer, x, y):
    p = T / layer / str(Z) / str(x) / f"{y}.img"
    if not p.exists() or p.stat().st_size == 0:
        return None
    try:
        return np.asarray(Image.open(io.BytesIO(p.read_bytes())).convert("L"), float)
    except Exception:
        return None


def mosaic(layer, lat, lon):
    fx, fy = txy(lat, lon)
    x0, y0 = int(fx), int(fy)
    im = np.full((768, 768), np.nan)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            t = tile(layer, x0 + dx, y0 + dy)
            if t is not None:
                im[(dy + 1) * 256:(dy + 2) * 256, (dx + 1) * 256:(dx + 2) * 256] = t
    cx, cy = 256 + (fx - x0) * 256, 256 + (fy - y0) * 256
    return im, cx, cy


def blocks(a, b=8):
    h = a.shape[0] // b * b
    a = a[:h, :h].reshape(h // b, b, h // b, b)
    return np.nanmean(a, (1, 3)), np.nanstd(a, (1, 3))


def one(args):
    site, lat, lon = args
    yy, xx = np.mgrid[0:768, 0:768]
    out = {"site": site}
    ims = {}
    for e, layer in ERA.items():
        im, cx, cy = mosaic(layer, lat, lon)
        r = np.hypot(xx - cx, yy - cy) * PX_M
        ok = ~np.isnan(im)
        if ok.mean() < 0.3 or (ok & (r < 300)).sum() < 0.7 * (r < 300).sum():
            ims[e] = None
            out[f"edge_{e}"] = out[f"flat_{e}"] = ""
            continue
        im = (im - np.nanmean(im)) / (np.nanstd(im) + 1e-6)
        ims[e] = (im, r)
        gx = np.abs(np.diff(im, axis=1))[:-1, :]
        gy = np.abs(np.diff(im, axis=0))[:, :-1]
        g = np.hypot(gx, gy)
        m = (r[:-1, :-1] < 300) & ~np.isnan(g)
        out[f"edge_{e}"] = round(float(g[m].mean()), 4)
        bm, bs = blocks(im)
        br, _ = blocks(r)
        mb = (br < 300) & ~np.isnan(bs)
        out[f"flat_{e}"] = round(float((bs[mb] < 0.15).mean()), 4)
    now = ims.get("now")
    for e in ("1975", "1965", "1947"):
        for k in ("corr", "dedge", "dflat"):
            out[f"{k}_{e}"] = ""
        if now is None or ims.get(e) is None:
            continue
        a, _ = blocks(now[0])
        b, _ = blocks(ims[e][0])
        br, _ = blocks(now[1])
        m = (br < 300) & ~np.isnan(a) & ~np.isnan(b)
        out[f"corr_{e}"] = round(float(np.corrcoef(a[m], b[m])[0, 1]), 4) if m.sum() > 20 else ""
        out[f"dedge_{e}"] = round(out["edge_now"] - out[f"edge_{e}"], 4)
        out[f"dflat_{e}"] = round(out[f"flat_{e}"] - out["flat_now"], 4)
    old = next((e for e in ("1947", "1965") if out.get(f"corr_{e}", "") != ""), None)
    for k in ("corr", "dedge", "dflat"):
        out[f"{k}_old"] = out[f"{k}_{old}"] if old else ""
    out["corr_old_100"] = ""
    if old:
        a, _ = blocks(now[0])
        b, _ = blocks(ims[old][0])
        br, _ = blocks(now[1])
        m = (br < 100) & ~np.isnan(a) & ~np.isnan(b)
        if m.sum() > 8:
            out["corr_old_100"] = round(float(np.corrcoef(a[m], b[m])[0, 1]), 4)
    return out


def run(src, dst):
    S = [r for r in csv.DictReader((D / src).open(encoding="utf-8")) if r.get("use") == "1" and r["lat"]]
    jobs = [(r["site"], float(r["lat"]), float(r["lon"])) for r in S]
    with ProcessPoolExecutor(16) as ex:
        res = list(ex.map(one, jobs, chunksize=8))
    cols = list(res[0].keys())
    with (D / dst).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(res)
    return {"地点": len(res), **{c: round(float(np.mean([r[c] != "" for r in res])), 3) for c in cols if c != "site"}}


if __name__ == "__main__":
    summ = {"sites.csv": run("sites.csv", "aerial_change.csv"), "sites_wide.csv": run("sites_wide.csv", "aerial_change_wide.csv"),
            "説明": "各列の値は、値がある地点の割合"}
    (D / "aerial_change_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))
