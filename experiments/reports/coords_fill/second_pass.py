"""位置の無い孔の 2 回目：福岡市の公民館の一覧（オープンデータ）と、標高で絞った点。
使い方: uv run python experiments/reports/coords_fill/second_pass.py
入力:   data/derived/boring.db、福岡市 公民館の CSV（BODIK「福岡市 公民館」、CC BY。KOUMINKAN に置いたもの）
出力:   second_pass.csv（孔ごとの候補・方法・確かめ）
標高で絞った点: 中心の点（町丁目の代表点や施設の点）から半径 R の中で、5 m 標高が書かれた孔口標高と ±1 m の点のうち、
  中心に一番近い点。位置は町丁目・施設の中で数百 m ずれうるが、標高（地形の列）は合う。
"""
import csv, io, math, sqlite3, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments/features"))
from terrain import KX, KY, elev  # noqa: E402
OUT = Path(__file__).parent
KOUMINKAN = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/kouminkan.csv")


def kouminkan():
    t = KOUMINKAN.read_bytes().decode("cp932")
    return {r["名称"]: (float(r["緯度"]), float(r["経度"]), r["住所"]) for r in csv.DictReader(io.StringIO(t)) if r["緯度"]}


def constrained(lat, lon, w, r_km, tol=1.0):
    g = np.arange(-r_km, r_km + 1e-9, 0.01)
    dx, dy = np.meshgrid(g, g)
    m = np.hypot(dx, dy) <= r_km
    la, lo, d = lat + dy[m] / KY, lon + dx[m] / KX, np.hypot(dx[m], dy[m])
    e = elev(la, lo)
    ok = np.isfinite(e) & (np.abs(e - w) <= tol)
    if not ok.any():
        return None
    k = np.argmin(np.where(ok, d, np.inf))
    return round(float(la[k]), 6), round(float(lo[k]), 6), round(float(d[k]) * 1000), round(float(e[k]), 1)


K = kouminkan()
# 工事 → (方法, 中心の点 or 公民館の名前, 半径 km)
PLAN = {
    "大池公民館増築工事地質調査業務委託": ("公民館", "大池公民館", None),
    "今津公民館改築工事地質調査委託": ("公民館", "今津公民館", None),
    "元岡公民館改築工事地質調査委託": ("公民館", "元岡公民館", None),
    "壱岐公民館・老人いこいの家複合施設改築工事地質調査業務委託": ("公民館", "壱岐公民館", None),
    "下原824号線地質調査委託": ("標高", None, 0.4),                          # 下原二丁目（1 回目の候補）
    "主要地方道大野城二丈線橋梁検討業務委託": ("標高", (33.53649, 130.43179), 0.4),  # 曰佐五丁目（OSM）
    "次源田池地質調査業務委託": ("標高", None, 0.4),                              # 筑紫丘二丁目（1 回目の候補）
    "香椎跨線人道橋地質調査業務委託": ("標高", None, 0.4),                        # 香椎駅東一丁目（1 回目の候補）
    "雁の巣レクリエーションセンター全天候型多目的グラウンド新築工事地質調査業務委託": ("標高", (33.677783, 130.398896), 0.6),
    "雁の巣レクリエーションセンター全天候型多目的グラウンド新築工事地質業務委託": ("標高", (33.677783, 130.398896), 0.6),
    "千里納骨堂改築工事地質調査": ("標高", None, 0.4),
    "元岡中学校校舎増築工事地質調査委託": ("標高", None, 0.25),                  # 学校の点（OSM）の敷地の中
    "元岡小学校校舎増築工事地質調査委託": ("標高", None, 0.25),
    "福岡市立玄界診療所新築工事地質調査委託": ("施設", (33.68227, 130.23529, "玄界島の渡船場（島の集落）"), None),
}


def main():
    con = sqlite3.connect(ROOT / "data/derived/boring.db")
    cand = {r["project"]: r for r in csv.DictReader((OUT / "candidates.csv").open(encoding="utf-8"))}
    rows = con.execute("select borehole_id, project_key, elevation_written_m from boreholes where source_id='city' and lat is null").fetchall()
    out = []
    for bid, pk, w in rows:
        if pk not in PLAN:
            continue
        how, ref, r = PLAN[pk]
        if how == "公民館":
            la, lo, addr = K[ref]
            dem = float(elev([la], [lo])[0])
            ck = "比べない（仮の基準）" if w is None or w <= 2 else ("合う" if abs(w - dem) <= 3 else "合わない")
            out.append({"id": bid, "project": pk, "method": f"福岡市の公民館の一覧（{ref}、{addr}）", "lat": la, "lon": lo,
                        "moved_m": 0, "written_m": w, "dem_m": round(dem, 1), "check": ck})
        elif how == "施設":
            dem = float(elev([ref[0]], [ref[1]])[0])
            out.append({"id": bid, "project": pk, "method": f"{ref[2]}の点（OSM）", "lat": ref[0], "lon": ref[1], "moved_m": 0,
                        "written_m": w, "dem_m": round(dem, 1), "check": "比べない（仮の基準）"})
        else:
            c = ref or (float(cand[pk]["lat"]), float(cand[pk]["lon"]))
            if w is None:
                sib = [x for x in rows if x[1] == pk and x[2] is not None and x[2] > 2]
                w = sib[0][2] if sib else None
            if w is None or w <= 2:
                out.append({"id": bid, "project": pk, "method": "標高で絞れない（仮の基準）", "lat": "", "lon": "", "moved_m": "", "written_m": w,
                            "dem_m": "", "check": "置かない"})
                continue
            res = constrained(c[0], c[1], w, r)
            out.append({"id": bid, "project": pk, "method": f"中心から {int(r * 1000)} m 以内で 5 m 標高が ±1 m の一番近い点",
                        "lat": res[0] if res else "", "lon": res[1] if res else "", "moved_m": res[2] if res else "",
                        "written_m": w, "dem_m": res[3] if res else "", "check": "合う（標高で選んだ）" if res else "見つからない"})
    with (OUT / "second_pass.csv").open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(out[0])); wr.writeheader(); wr.writerows(out)
    for o in out:
        print(o["project"][:24], o["written_m"], "→", o["dem_m"], o["moved_m"], o["check"], o["method"][:40])


if __name__ == "__main__":
    main()
