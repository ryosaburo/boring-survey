"""E52：福岡の柱状図 1 本ごとの、液状化の簡易計算（FL・PL）。

式: 国土交通省「液状化ハザードマップ作成の手引き」資料編 p.62-63 に載る、道路橋示方書Ⅴ（平成 29 年）の方法
  https://www1.mlit.go.jp/toshi/content/001410674.pdf
  FL = R/L、R = cw・RL（cw = 1）、L = (1 − 0.015x)・kh・σv/σv'
  RL = 0.0882√((0.85Na + 2.1)/1.7)（Na < 14）、0.0882√(Na/1.7) + 1.6e-6 (Na − 14)^4.5（Na ≥ 14）
  Na = cFC (N1 + 2.47) − 2.47、N1 = 170N/(σvb' + 70)、cFC = 1 / (FC+20)/30 / (FC−16)/12（FC 10・40% で切り替え）
  礫（柱状図の名前が礫で終わる層）は D50 = 2 mm とみなし Na = N1。
  PL = ∫0〜20m max(0, 1 − FL)(10 − 0.5x) dx
対象の層: 深さ 20 m まで、地下水位より下、砂・礫・中身の書かれていない埋土。粘性土・岩・風化花崗岩（マサ）は対象外。
  地下水位が 10 m より深い孔は PL = 0。
仮定: FC は土の分類ごとの、福岡の土質試験の中央値（fines.json、1,823 試料。「低い／高い」は 25%・75% 点）。
  単位体積重量は水位より上 18、下 20、粘性土 17 kN/m³。地層の年代は柱状図から分からないので、古い砂も対象に入る（大きめに出る側）。
地下水位: 福岡市の PDF は柱状図の値、KuniJiban は XML の孔内水位の中央値（負の値は 0 = 地表）。
使う孔: 位置・地層・N 値（20 m までに 3 点以上）・地下水位があり、孔口の標高が 0 m 以上（海の上の調査を除く）、
  掘った深さが 10 m 以上か、N 値 50 以上に届いた孔。掘った深さより下は計算に入らない（complete = 20 m か N 値 50 に届いた）。
使い方: uv run python experiments/E52_liquefaction/calc.py → pl.csv（孔ごと、震度 0.20・0.28・0.35）
"""
import csv, json, math, re, sqlite3, collections
from pathlib import Path
import numpy as np
from soil import soil_class
H = Path(__file__).resolve().parent
ROOT = H.parents[1]
FINES = json.loads((H / "fines.json").read_text(encoding="utf-8"))["分類"]
TARGET = {"sand", "sand_gravelly", "silty_sand", "gravel", "fill"}
KH = (0.20, 0.28, 0.35)


def rl(na):
    na = max(na, 0.0)
    return 0.0882 * math.sqrt((0.85 * na + 2.1) / 1.7) if na < 14 else 0.0882 * math.sqrt(na / 1.7) + 1.6e-6 * (na - 14) ** 4.5


def cfc(fc):
    return 1.0 if fc < 10 else (fc + 20) / 30 if fc < 40 else (fc - 16) / 12


def profile(layers, spt, gw, kh, fckey="FC"):
    """layers [(top, bottom, 名前)]、spt [(深さ, N)] → PL と、試験ごとの (深さ, 分類, N, FL または None, 受け持つ厚さ)"""
    L = [(a, b, soil_class(s)) for a, b, s in layers if a is not None and b is not None and b > a]
    cls = lambda z: next((c for a, b, c in L if a <= z < b), L[-1][2] if L else "other")  # noqa: E731
    S = sorted((z, n) for z, n in spt if z is not None and n is not None and 0 < z <= 20.5)
    zs = np.arange(0.05, 20.5, 0.1)
    gam = np.array([17.0 if cls(z) == "clay" else (18.0 if z <= gw else 20.0) for z in zs])
    sv = np.cumsum(gam) * 0.1
    out, pl = [], 0.0
    for i, (z, n) in enumerate(S):
        top = 0.0 if i == 0 else (S[i - 1][0] + z) / 2
        bot = min(20.0, (z + S[i + 1][0]) / 2 if i + 1 < len(S) else z + 0.5)
        c = cls(z); s = float(np.interp(z, zs, sv)); e = s - 9.8 * max(0, z - gw)
        fl = None
        if c in TARGET and z > gw and gw <= 10 and z <= 20:
            fc = FINES[c][fckey]; n1 = 170 * n / (e + 70)
            na = n1 if c == "gravel" else cfc(fc) * (n1 + 2.47) - 2.47
            fl = rl(na) / ((1 - 0.015 * z) * kh * s / e)
            for x in np.arange(max(top, gw) + 0.05, bot, 0.1):
                if cls(x) in TARGET: pl += max(0, 1 - fl) * (10 - 0.5 * x) * 0.1
        out.append((z, c, n, None if fl is None else round(fl, 2), round(bot - top, 2)))
    return pl, out


def xml_gw(p):
    t = p.read_bytes().decode("cp932", "ignore")
    v = [float(x) for x in re.findall(r"<孔内水位_孔内水位>\s*(-?[\d.]+)\s*<", t)]
    v = [max(0.0, x) for x in v if x > -5 and x < 100]
    return float(np.median(v)) if v else None


def holes():
    """計算に使う孔と、外した理由の数"""
    con = sqlite3.connect(ROOT / "data/derived/boring.db"); con.row_factory = sqlite3.Row
    LY, SP = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(list)
    for r in con.execute("select * from layers order by borehole_id, seq"): LY[r["borehole_id"]][r["kind"]].append((r["top_m"], r["bottom_m"], r["soil"]))
    for r in con.execute("select borehole_id, depth_m, n_value from spt"): SP[r["borehole_id"]].append((r["depth_m"], r["n_value"]))
    out, why = [], collections.Counter()
    for b in con.execute("select * from boreholes order by borehole_id"):
        i = b["borehole_id"]; why["孔"] += 1
        if b["lat"] is None or (b["coord_dms_ok"] == 0 and b["pos_quality"] == "written"): why["位置が無い"] += 1; continue
        ly = LY[i].get("soil") or LY[i].get("engineering")
        if not ly: why["地層が無い"] += 1; continue
        sp = [(z, n) for z, n in SP[i] if z is not None and n is not None]
        if sum(z <= 20 for z, _ in sp) < 3: why["N 値が 3 点未満"] += 1; continue
        gw = b["groundwater_m"]
        if gw is None and i.startswith("kuni"):
            s, k = i.split("_", 1); p = ROOT / ("data/kunijiban_wide/xml/boring" if s == "kuniw" else "data/kunijiban/xml/boring") / f"{k}.xml"
            gw = xml_gw(p) if p.exists() else None
        if gw is None: why["地下水位が無い"] += 1; continue
        el = b["elevation_m"]
        if el is not None and el < 0: why["孔口が海面より下"] += 1; continue
        deep = max(z for z, _ in sp); hard = any(n >= 50 for _, n in sp)
        if deep < 10 and not hard: why["10 m 未満で N 値 50 にも届かない"] += 1; continue
        why["使った"] += 1
        out.append(dict(id=i, lat=b["lat"], lon=b["lon"], elev=el, gw=max(0, gw), layers=ly, spt=sp, complete=int(deep >= 19 or hard),
                        year=b["survey_year"] or b["fiscal_year"], city=b["in_fukuoka_city"], name=b["name"]))
    return out, why


def main():
    B, why = holes()
    with (H / "pl.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["id", "lat", "lon", "elev_m", "gw_m", "city", "year", "complete"] + [f"pl_{k:.2f}" for k in KH] + ["pl_0.28_fc_low", "pl_0.28_fc_high", "target_m"])
        for b in B:
            p = [profile(b["layers"], b["spt"], b["gw"], k) for k in KH]
            q = [profile(b["layers"], b["spt"], b["gw"], 0.28, f)[0] for f in ("FC25", "FC75")]
            w.writerow([b["id"], round(b["lat"], 6), round(b["lon"], 6), b["elev"], b["gw"], b["city"], b["year"], b["complete"]] + [round(x[0], 2) for x in p] + [round(x, 2) for x in q]
                       + [round(sum(t for *_, f, t in p[0][1] if f is not None), 1)])
    (H / "calc_counts.json").write_text(json.dumps({"定義": __doc__, "孔の数": dict(why)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(dict(why))


if __name__ == "__main__":
    # 手計算との照合：N=10、深さ 5 m、水位 1 m、砂（FC 7%）、kh 0.2
    pl, o = profile([(0, 20, "砂")], [(5.0, 10)], 1.0, 0.2)
    s, e = 18 + 80, 18 + 80 - 39.2; n1 = 1700 / (e + 70); want = 0.0882 * math.sqrt((0.85 * n1 + 2.1) / 1.7) / (0.925 * 0.2 * s / e)
    assert abs(o[0][3] - want) < 0.02, (o, want)
    main()
