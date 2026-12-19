"""広い範囲の KuniJiban（data/kunijiban_wide/）を、学習にだけ足す地点の表にする（E21）。今の sites.csv は変えない。

使い方: uv run python experiments/features/build_wide.py   （先に download_kunijiban_wide.py。途中まで取れた XML でも回せる）
出力（data/derived/）:
  sites_wide.csv               sites.csv と同じ列（in_city = 0）
  terrain_features_wide.csv    terrain_features.csv と同じ列（地形分類の列も同じ並び）
  gsj_features_r20_wide.csv    gsj_features_r20.csv と同じ列（地点の標高は孔口標高、無ければ 5 m 標高）
  gsj_features_r20_dem_wide.csv  同じ列で 5 m 標高（標高のずれの地点に使う）
  gsj_features_r20_hdep_wide.csv gsj_features_r20_hdep.csv と同じ列
  sites_wide_summary.json      数と外した理由
作り方: scripts/build_dataset.py の kuni_rows と同じ（測地系 0 は世界測地系へ直す、N 値は合計打撃回数、
  支持層の深さ・project の鍵も同じ関数）。5 m 標高は地理院タイル（fetch_gsi_tiles.py と同じ層・範囲）を足して取り、
  terrain.py の elev で引く。use=0 の条件と flag_elev（孔口標高と 5 m 標高の差が 5 m 以上）も build_dataset.py と同じ。
  地点どうしの重なり（20 m 未満・掘った深さの差 0.5 m 以下）は、広い範囲の中で先に出たほうを残す。
"""
import csv
import json
import math
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "scripts", ROOT / "experiments" / "features", ROOT / "experiments" / "lib"):
    sys.path.insert(0, str(p))
import build_dataset as bd  # noqa: E402
import fetch_gsi_tiles as ft  # noqa: E402
import terrain as tr  # noqa: E402
from check_datum import tokyo_to_jgd  # noqa: E402
from common import KX as CKX, KY as CKY, LAT0, LON0  # noqa: E402
from gsj_strata_features import features as gsj_features  # noqa: E402
from gsj_variants import hdep_rows  # noqa: E402

D = ROOT / "data" / "derived"
W = ROOT / "data" / "kunijiban_wide"


def parse(f):
    t = open(f, "rb").read().decode("cp932", errors="replace")
    i = Path(f).stem
    g = bd.g
    try:
        lat = float(g(t, "緯度_度")) + float(g(t, "緯度_分")) / 60 + float(g(t, "緯度_秒")) / 3600
        lon = float(g(t, "経度_度")) + float(g(t, "経度_分")) / 60 + float(g(t, "経度_秒")) / 3600
    except (TypeError, ValueError):
        lat = lon = None
    code = g(t, "測地系")
    if code == "0" and lat is not None:
        lat, lon = tokyo_to_jgd(lat, lon)
    spt = []
    for blk in re.findall(r"<標準貫入試験>(.*?)</標準貫入試験>", t, re.S):
        spt.append((bd.fnum(g(blk, "標準貫入試験_開始深度")), bd.fnum(g(blk, "標準貫入試験_合計打撃回数"))))
    nl = 0
    for tag in ("土質岩種区分", "工学的地質区分名現場土質名"):
        nl += len([1 for blk in re.findall(r"<%s>(.*?)</%s>" % (tag, tag), t, re.S) if bd.fnum(g(blk, tag + "_下端深度")) is not None])
    total = bd.fnum(g(t, "総掘進長")) or bd.fnum(g(t, "総削孔長"))
    depth, reached, last = bd.n50(spt, total)
    return {"site": "kuniw_" + i, "src": "kuni_wide", "lat": lat, "lon": lon, "in_city": 0,
            "pos_quality": "written_tokyo_converted" if code == "0" else "written",
            "survey_year": (g(t, "調査期間_開始年月日") or "")[:4], "elev_m": bd.fnum(g(t, "孔口標高")), "elev_local_bm": 0,
            "dem_m": None, "total_depth_m": total, "n_spt": len([s for s in spt if s[0] is not None and s[1] is not None]),
            "n50_depth_m": depth, "n50_reached": reached, "last_spt_m": last, "n_layers": nl,
            "name": (g(t, "調査名") or "") + " " + (g(t, "ボーリング名") or ""), "project": bd.project_key(g(t, "調査名") or i)}


def fetch_tiles(pts):
    n_new = 0
    for layer, z, ext, r_km in ft.LAYERS:
        need = set()
        for lat, lon in pts:
            need |= ft.tiles_around(lat, lon, z, r_km)
        for x, y in sorted(need):
            dest = ft.OUT / "tiles" / layer / str(z) / str(x) / f"{y}.{ext}"
            if dest.exists():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            body = b""
            for k in range(4):
                try:
                    body = urllib.request.urlopen(urllib.request.Request(ft.URL.format(layer=layer, z=z, x=x, y=y, ext=ext), headers=ft.UA), timeout=30).read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        break
                    time.sleep(2 * (k + 1))
                except Exception:  # noqa: BLE001
                    time.sleep(2 * (k + 1))
            dest.write_bytes(body)
            n_new += 1
            time.sleep(0.1)
    return n_new


def write(name, rows, cols=None):
    cols = cols or list(rows[0].keys())
    with (D / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(rows)


def main():
    order = [x.strip() for x in (W / "new_ids.txt").read_text(encoding="utf-8").split() if x.strip()]
    files = [W / "xml" / "boring" / f"{i}.xml" for i in order]
    files = [f for f in files if f.exists() and f.stat().st_size > 0]
    rows = [parse(f) for f in files]
    pts = [(r["lat"], r["lon"]) for r in rows if r["lat"] is not None]
    n_new = fetch_tiles(pts)
    has = [r for r in rows if r["lat"] is not None]
    dem = tr.elev([r["lat"] for r in has], [r["lon"] for r in has])
    for r, e in zip(has, dem):
        r["dem_m"] = round(float(e), 2) if np.isfinite(e) else None
    why, kept = Counter(), []
    for r in rows:
        r["elev_plus100"] = 0
        if r["elev_m"] is not None and r["dem_m"] is not None and 95 <= r["elev_m"] - r["dem_m"] <= 105:
            r["elev_m"], r["elev_plus100"] = round(r["elev_m"] - 100, 3), 1
        r["flag_elev"] = int(r["elev_m"] is not None and r["dem_m"] is not None and abs(r["elev_m"] - r["dem_m"]) >= 5)
        reason = ""
        if r["lat"] is None:
            reason = "位置が無い"
        elif not r["n_spt"] or r["n50_depth_m"] is None:
            reason = "標準貫入試験が無い"
        elif r["dem_m"] is None:
            reason = "DEM の値が無い（海の上の見込み）"
        else:
            for k in kept:
                if math.hypot((r["lat"] - k["lat"]) * bd.KY, (r["lon"] - k["lon"]) * bd.KX) * 1000 < 20 and \
                        abs((r["total_depth_m"] or 0) - (k["total_depth_m"] or 0)) <= 0.5:
                    reason = "同じ調査の重なり（" + k["site"] + "）"
                    break
        r["use"], r["exclude_reason"] = (0, reason) if reason else (1, "")
        why[re.sub(r"（.*", "", reason) or "使う"] += 1
        if not reason:
            kept.append(r)
    cols = next(csv.reader((D / "sites.csv").open(encoding="utf-8")))
    write("sites_wide.csv", rows, cols)

    pos = [r for r in rows if r["lat"] is not None]
    # 地形（terrain_features.csv と同じ列）
    tcols = next(csv.reader((D / "terrain_features.csv").open(encoding="utf-8")))
    keep_lf = [c[3:] for c in tcols if c.startswith("lf_") and c != "lf_other"]
    keep_lfa = [c[4:] for c in tcols if c.startswith("lfa_") and c != "lfa_other"]
    trows = []
    for r in pos:
        vals = tr.encode(tr.point_features(r["lat"], r["lon"]), keep_lf, keep_lfa)
        trows.append(dict(zip(tcols, [r["site"]] + vals)))
    write("terrain_features_wide.csv", trows, tcols)
    # 産総研の層（gsj_strata_features と gsj_variants と同じ関数）
    G = list(csv.DictReader((ROOT / "data" / "gsj" / "strata_2013.csv").open(encoding="utf-8")))
    gxy = np.array([[(float(g["lon"]) - LON0) * CKX, (float(g["lat"]) - LAT0) * CKY] for g in G])
    sxy = np.array([[(r["lon"] - LON0) * CKX, (r["lat"] - LAT0) * CKY] for r in pos])
    sel = np.array([r["elev_m"] if r["elev_m"] is not None else (r["dem_m"] if r["dem_m"] is not None else np.nan) for r in pos], float)
    sdem = np.array([r["dem_m"] if r["dem_m"] is not None else (r["elev_m"] if r["elev_m"] is not None else np.nan) for r in pos], float)
    for name, ev in (("gsj_features_r20_wide.csv", sel), ("gsj_features_r20_dem_wide.csv", sdem)):
        fr, _ = gsj_features(G, gxy, sxy, ev, 0.02)
        write(name, [{"site": r["site"], **x} for r, x in zip(pos, fr)])
    write("gsj_features_r20_hdep_wide.csv", [{"site": r["site"], **x} for r, x in zip(pos, hdep_rows(G, gxy, sxy))])
    use = [r for r in rows if r["use"]]
    summ = {"定義": __doc__.strip(), "XML の地点": len(rows), "学習に使える地点（use=1）": len(use),
            "うち支持層に届いた": sum(r["n50_reached"] == 1 for r in use), "うち標高のずれ": sum(r["flag_elev"] for r in use),
            "外した理由ごとの数": dict(why), "足したタイル": n_new,
            "福岡市の中心からの距離（km、use=1）": {q: round(float(np.quantile([math.hypot((r["lat"] - 33.59) * 110.95, (r["lon"] - 130.40) * 92.7) for r in use], v)), 1)
                                           for q, v in (("最小", 0), ("中央値", 0.5), ("最大", 1))} if use else {}}
    (D / "sites_wide_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
