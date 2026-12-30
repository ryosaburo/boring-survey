"""アプリが読む JSON を、データベース（data/derived/boring.db）と release/grid.json から書き出す。

使い方: uv run python scripts/export_app_data.py
出力:   public/data/holes.json      孔の一覧（位置のある孔。1 行 = columns の並び）
        public/data/holes/<id>.json 孔ごとの地層と N 値
        public/data/grid.json       release/grid.json の写し
        public/data/sources.json    出典
地層は岩石・土の区分（soil）。それが無い孔は、工学的地質区分（engineering）の名前を使う。
支持層の深さは n50_cont3m（N 値 50 以上が下 3 m も続く最初の深さ。モデルと同じ定義）。
位置: 柱状図の度分秒が 60 を超え（coord_dms_ok = 0）、住所で置き直していない孔（pos_quality = written）は、
      位置が信用できないので出さない。pos は位置の出どころ（written / written_tokyo_converted / address / manual）。
"""
import json
import shutil
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "data"


def main():
    con = sqlite3.connect(ROOT / "data" / "derived" / "boring.db")
    con.row_factory = sqlite3.Row
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "holes").mkdir(parents=True)
    sup = {r["borehole_id"]: r for r in con.execute("select * from support_layer where definition='n50_cont3m'")}
    cols = ["id", "src", "lat", "lon", "name", "year", "total_m", "support_m", "reached", "max_spt_m", "pdf", "pos"]
    rows, dropped = [], []
    for b in con.execute("select * from boreholes where lat is not null order by borehole_id"):
        if b["coord_dms_ok"] == 0 and b["pos_quality"] == "written":
            dropped.append(b["borehole_id"])
            continue
        s = sup.get(b["borehole_id"])
        year = b["survey_year"] or b["fiscal_year"]
        rows.append([b["borehole_id"], b["source_id"], round(b["lat"], 6), round(b["lon"], 6), b["name"], year,
                     b["total_depth_m"], s["depth_m"] if s else None, s["reached"] if s else None,
                     s["max_spt_m"] if s else None, b["source_url"], b["pos_quality"]])
        layers = [[l["top_m"], l["bottom_m"], l["soil"], l["color"]] for l in con.execute(
            "select * from layers where borehole_id=? and kind=(select max(kind) from layers where borehole_id=?) order by seq",
            (b["borehole_id"], b["borehole_id"]))]
        spt = [[p["depth_m"], p["n_value"]] for p in con.execute(
            "select depth_m, n_value from spt where borehole_id=? order by seq", (b["borehole_id"],)) if p["depth_m"] is not None]
        (OUT / "holes" / f"{b['borehole_id']}.json").write_text(
            json.dumps({"layers": layers, "spt": spt, "gw_m": b["groundwater_m"], "elev_m": b["elevation_m"]}, ensure_ascii=False,
                       separators=(",", ":")), encoding="utf-8")
    (OUT / "holes.json").write_text(json.dumps({"columns": cols, "rows": rows}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    shutil.copy(ROOT / "release" / "grid.json", OUT / "grid.json")
    src = {r["source_id"]: r["attribution"] for r in con.execute("select * from sources")}
    (OUT / "sources.json").write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print("位置が信用できず出さない孔", dropped)
    print("孔", len(rows), "支持層に届いた", sum(1 for r in rows if r[8] == 1), f"合計 {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
