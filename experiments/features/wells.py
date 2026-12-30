"""全国地下水資料台帳（井戸）から、地点ごとの「近くの井戸で岩が出た深さ」の特徴を作る。目的の値（N 値）は使わない。
地層  data/wells/40.zip（国交省 F9、福岡県）。位置  data/wells/f9_wells_2003.csv（shiwaku/mlit-groundwater-well-registry、PDL1.0）。
つなぎ方  市区町村コード・深さ・水位・揚水量が同じで、どちらの表でも 1 本だけのもの。
使う位置  POS_QUALITY=unique で、福岡市の井戸は台帳の区の中（境界から 0.3 km まで）、周りの市町は町名の点から 2 km 以内。
岩の上面  一番下の層から上へ、名前が岩・頁岩・マサ（真砂）である層が続く間の、一番上の深さ。一番下が岩でなければ「掘った深さまで岩なし」。
出力  data/derived/wells.csv、wells_features.csv、wells_features_shuf.csv（岩の深さを井戸どうしで入れ替えた偽物）、experiments/E55_wells/results/wells.json"""
import csv, io, json, re, sys, zipfile
from pathlib import Path
import numpy as np, pandas as pd
from shapely.geometry import Point
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from common import D, EXP, ROOT, wards, xy_of  # noqa: E402
n = lambda s: pd.to_numeric(s, errors="coerce")
WARD = {131: "東区", 132: "博多区", 133: "中央区", 134: "南区", 135: "西区", 136: "城南区", 137: "早良区"}
ROCK = re.compile("岩|頁|マサ|まさ|真砂"); NOT = re.compile("岩塊|転石|玉石|岩混|岩片")


def layers(g):
    p = str(g).split("|"); L = []
    for i in range(0, len(p) - 2, 3):
        try: L.append((float(p[i]), p[i + 2]))
        except ValueError: return []
    return L


def top(L):
    t = None
    for i in range(len(L) - 1, -1, -1):
        if not ROCK.search(L[i][1]) or NOT.search(L[i][1]): break
        t = L[i - 1][0] if i else 0.0
    return t


def table():
    a = pd.read_csv(io.StringIO(zipfile.ZipFile(ROOT / "data/wells/40.zip").read("40.dat").decode("cp932", "replace")), sep="\t", dtype=str, quoting=3)
    b = pd.read_csv(ROOT / "data/wells/f9_wells_2003.csv", dtype=str); b = b[n(b.PREF) == 40].copy()
    K = ["city", "dep", "nw", "q"]
    for d in (a, b): d["city"], d["dep"], d["nw"], d["q"] = n(d.CITY), n(d.DEP).round(1), n(d.NWL_01).fillna(0).round(1), n(d.Q_01).fillna(0).round(0)
    a, b = a[~a.duplicated(K, keep=False)], b[~b.duplicated(K, keep=False)]
    m = a[K + ["ADR", "GEOLOGY", "NEN"]].merge(b[K + ["LON", "LAT", "POS_QUALITY", "ADR_DIST_KM"]], on=K)
    m["lon"], m["lat"], m["adrd"] = n(m.LON), n(m.LAT), n(m.ADR_DIST_KM)
    m = m[m.lon.between(130.0, 130.6) & m.lat.between(33.35, 33.8)].copy(); W = dict(wards())
    city = m.city.between(131, 137); cnt = {"つながった（市内）": int(city.sum())}
    ok = [W[WARD[int(c)]].buffer(0.003).contains(Point(x, y)) if 131 <= c <= 137 else bool(d < 2) for c, x, y, d in zip(m.city, m.lon, m.lat, m.adrd)]
    m = m[np.array(ok) & (m.POS_QUALITY == "unique")].copy()
    L = [layers(g) for g in m.GEOLOGY]; m["rock"] = [top(l) if l else None for l in L]; m["ok"] = [bool(l) for l in L]
    m = m[m.ok]; m["rock"] = m.rock.astype(float); c = m.city.between(131, 137)
    cnt |= {"位置と地層が使える（市内）": int(c.sum()), "岩あり（市内）": int((c & m.rock.notna()).sum()), "位置と地層が使える（周りの市町）": int((~c).sum()), "岩あり（周り）": int((~c & m.rock.notna()).sum())}
    m["x"], m["y"] = xy_of(m.lon, m.lat); return m.reset_index(drop=True), cnt


def feats(S, w, rock):
    has = np.isfinite(rock); X, Y, R = w.x.values[has], w.y.values[has], rock[has]; out = []
    for x, y in S:
        d = np.hypot(X - x, Y - y); o = np.argsort(d)[:5]; dn = np.hypot(w.x.values[~has] - x, w.y.values[~has] - y); q = 1 / (d[o] + 0.3)
        j = dn.argmin(); out.append([d[o[0]], R[o[0]], float((q * R[o]).sum() / q.sum()), float(d[o].mean()), int((d < 1).sum()), dn[j], w.dep.values[~has][j]])
    return out


if __name__ == "__main__":
    w, cnt = table(); w[["city", "ADR", "NEN", "dep", "rock", "lon", "lat", "x", "y", "GEOLOGY"]].to_csv(D / "wells.csv", index=False)
    s = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["lat"]]; x, y = xy_of([r["lon"] for r in s], [r["lat"] for r in s])
    H = ["well_d1", "well_rock1", "well_rock_idw5", "well_d5", "well_n1km", "well_norock_d1", "well_norock_dep1"]; r = w.rock.values.copy()
    rs = r.copy(); i = np.where(np.isfinite(r))[0]; rs[i] = np.random.default_rng(0).permutation(r[i])
    for f, v in (("wells_features.csv", r), ("wells_features_shuf.csv", rs)):
        pd.DataFrame(np.round(feats(list(zip(x, y)), w, v), 4), columns=H).assign(site=[q["site"] for q in s])[["site"] + H].to_csv(D / f, index=False)
    (EXP / "E55_wells/results/wells.json").write_text(json.dumps(cnt, ensure_ascii=False, indent=1), encoding="utf-8"); print(cnt); print(w.rock.describe())
