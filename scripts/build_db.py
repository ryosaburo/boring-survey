"""db/schema.sql の SQLite を、元のファイルから作り直す。

使い方: uv run python scripts/build_db.py            （全部の孔＋格子の推定）
        uv run python scripts/build_db.py --grid-only （release/ の格子の推定だけ。data/ が無くても動く）
先に:   scripts/build_dataset.py、experiments/features/build_wide.py
出力:   data/derived/boring.db（失敗したときは前の DB を残す）

位置・標高の補正・use などは sites.csv / sites_wide.csv の値をそのまま使い（ここで計算し直さない）、
土層と標準貫入試験は boreholes.json と KuniJiban の XML から読む。
db/corrections.csv の修正は DB にだけ当てる。学習用の CSV には反映されない。
"""
import argparse
import csv
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "experiments" / "features")]
import coord_check  # noqa: E402
from build_dataset import fnum, g  # noqa: E402
from spt_depths import row as spt_depths_row  # noqa: E402

SOURCES = [
    ("city", "福岡市 地質調査（ボーリング）調査データ", "福岡市 地質調査（ボーリング）調査データ（CC BY）"),
    ("kuni", "KuniJiban（福岡市内と周り）", "国土地盤情報検索サイト（KuniJiban）の地盤情報"),
    ("kuni_wide", "KuniJiban（広い範囲）", "国土地盤情報検索サイト（KuniJiban）の地盤情報"),
]
KUNI_LAYER_TAGS = (("soil", "土質岩種区分", "土質岩種区分1"),
                   ("engineering", "工学的地質区分名現場土質名", "工学的地質区分名現場土質名"))
CORRECTABLE = ("boreholes", "layers", "spt")
KEY_COLUMNS = {"borehole_id", "source_id", "kind", "seq", "coord_dms_ok", "in_fukuoka_city"}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def insert(con, table, row):
    cols = ",".join(row)
    con.execute(f"INSERT INTO {table} ({cols}) VALUES ({','.join('?' * len(row))})", list(row.values()))


def blank(x):
    return None if x in ("", None) else x


def borehole(s, **extra):
    """sites.csv の 1 行 → boreholes の 1 行。"""
    year = blank(s.get("survey_year"))
    row = {"borehole_id": s["site"], "source_id": s["src"], "name": s["name"].strip(), "project_key": s["project"],
           "lat": fnum(s["lat"]), "lon": fnum(s["lon"]), "pos_quality": blank(s["pos_quality"]),
           "in_city": int(s["in_city"]), "survey_year": int(year) if year and year.isdigit() else None,
           "elevation_m": fnum(s["elev_m"]), "elevation_written_m": fnum(s.get("elev_written")),
           "dem_m": fnum(s["dem_m"]), "total_depth_m": fnum(s["total_depth_m"]),
           "use_for_model": int(s["use"]), "exclude_reason": blank(s["exclude_reason"]),
           "flag_elev": int(s["flag_elev"] or 0)}
    row.update(extra)
    return row


def load_city(con, sites):
    found = sorted((ROOT / "data" / "artifacts").glob("福岡市地質データ_*/boreholes.json"))
    if not found:
        raise FileNotFoundError("data/artifacts/福岡市地質データ_*/boreholes.json（scripts/export_release.py）")
    data = {"city_" + b["id"]: b for b in json.loads(found[-1].read_text(encoding="utf-8"))}
    want = {k for k, s in sites.items() if s["src"] == "city"}
    if want != set(data):
        raise ValueError(f"sites.csv と boreholes.json の孔が合わない: {sorted(want ^ set(data))[:5]}")
    for bid, b in data.items():
        low = b.get("low_confidence")
        dms_ok = coord_check.combine(*(coord_check.text_dms_ok(b.get(k)) for k in ("lat_text", "lon_text")))
        insert(con, "boreholes", borehole(
            sites[bid], coord_dms_ok=None if dms_ok is None else int(dms_ok), source_url=b.get("source_url"), fiscal_year=b.get("fiscal_year"),
            groundwater_m=b.get("groundwater_m"), pdf_class=b.get("pdf_class"), read_by=b.get("read_by"),
            check_status=b.get("check"), low_confidence=None if low is None else int(low)))
        for i, L in enumerate(b.get("layers") or [], 1):
            insert(con, "layers", {"borehole_id": bid, "kind": "soil", "seq": i,
                                   **{k: L.get(k) for k in ("top_m", "bottom_m", "soil", "color", "note")}})
        for i, s in enumerate(b.get("spt") or [], 1):
            bl = (s.get("blows_10cm") or []) + [None] * 3
            insert(con, "spt", {"borehole_id": bid, "seq": i, "depth_m": s.get("depth_m"),
                                "blows_10cm_1": bl[0], "blows_10cm_2": bl[1], "blows_10cm_3": bl[2],
                                "n_value": s.get("n_value"), "penetration_cm": s.get("penetration_cm"),
                                "note": s.get("note")})


def load_kuni(con, sites, src, folder):
    for bid, s in sites.items():
        if s["src"] != src:
            continue
        path = ROOT / "data" / folder / "xml" / "boring" / (bid.split("_", 1)[1] + ".xml")
        t = path.read_bytes().decode("cp932", errors="replace")
        parts = [fnum(g(t, f"{axis}_{unit}")) for axis in ("緯度", "経度") for unit in ("分", "秒")]
        dms_ok = None if None in parts else int(all(coord_check.min_sec_ok(*parts[i:i + 2]) for i in (0, 2)))
        insert(con, "boreholes", borehole(s, coord_dms_ok=dms_ok, elevation_written_m=fnum(g(t, "孔口標高"))))
        for kind, tag, name_tag in KUNI_LAYER_TAGS:
            top, seq = 0.0, 0
            for blk in re.findall(r"<%s>(.*?)</%s>" % (tag, tag), t, re.S):
                bottom = fnum(g(blk, tag + "_下端深度"))
                if bottom is None:
                    continue
                seq += 1
                insert(con, "layers", {"borehole_id": bid, "kind": kind, "seq": seq, "top_m": top,
                                       "bottom_m": bottom, "soil": g(blk, tag + "_" + name_tag)})
                top = bottom
        for i, blk in enumerate(re.findall(r"<標準貫入試験>(.*?)</標準貫入試験>", t, re.S), 1):
            insert(con, "spt", {"borehole_id": bid, "seq": i,
                                "depth_m": fnum(g(blk, "標準貫入試験_開始深度")),
                                "n_value": fnum(g(blk, "標準貫入試験_合計打撃回数")),
                                "penetration_cm": fnum(g(blk, "標準貫入試験_合計貫入量"))})


def apply_corrections(con, path):
    for n, c in enumerate(read_csv(path), 2):
        where_at = f"{path.name} の {n} 行目"
        table, column = c["table_name"], c["column_name"]
        if table not in CORRECTABLE:
            raise ValueError(f"{where_at}: 直せない表 {table}")
        if column not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")} - KEY_COLUMNS:
            raise ValueError(f"{where_at}: 直せない列 {table}.{column}")
        keys = {"borehole_id": c["borehole_id"]}
        if table == "layers":
            keys["kind"] = c["kind"] or "soil"
        if table != "boreholes":
            keys["seq"] = int(c["seq"])
        where = " AND ".join(f"{k} = ?" for k in keys)
        old = con.execute(f"SELECT {column} FROM {table} WHERE {where}", list(keys.values())).fetchone()
        if old is None:
            raise ValueError(f"{where_at}: 対象の行が無い {keys}")
        con.execute(f"UPDATE {table} SET {column} = ? WHERE {where}", [blank(c["new_value"]), *keys.values()])
        insert(con, "corrections", {"borehole_id": c["borehole_id"], "table_name": table, "kind": keys.get("kind"),
                                    "seq": keys.get("seq"), "column_name": column, "old_value": old[0],
                                    "new_value": blank(c["new_value"]), "reason": c["reason"],
                                    "corrected_by": c["corrected_by"], "corrected_at": c["corrected_at"]})


def check_city(con):
    """修正を当てた後の位置で、福岡市内かを判定する。市外でも除外はせず、印を付けるだけ。"""
    polys = coord_check.load_city(ROOT / "data" / "derived" / "base_fukuoka.geojson")
    for bid, lat, lon in con.execute("SELECT borehole_id, lat, lon FROM boreholes").fetchall():
        inside = coord_check.in_city(lat, lon, polys)
        con.execute("UPDATE boreholes SET in_fukuoka_city = ? WHERE borehole_id = ?",
                    (None if inside is None else int(inside), bid))
    for label, where in (("分・秒が 60 以上", "coord_dms_ok = 0"), ("市の境界の外", "in_fukuoka_city = 0"),
                         ("福岡市の柱状図なのに市の外", "source_id = 'city' AND in_fukuoka_city = 0")):
        ids = [r[0] for r in con.execute(f"SELECT borehole_id FROM boreholes WHERE {where} ORDER BY 1")]
        print(f"座標の確認: {label} {len(ids)} 件", ids[:10] if ids else "")


def build_support_layer(con):
    spt = {}
    for bid, d, n in con.execute("SELECT borehole_id, depth_m, n_value FROM spt"):
        spt.setdefault(bid, []).append((d, n))
    for bid, values in spt.items():
        r = spt_depths_row(bid, values)
        if r["max_spt_m"] == "":  # 深さと N 値がそろった試験が 1 つも無い
            continue
        for definition, key in (("n50_first", "n50_depth"), ("n50_cont3m", "n50c3_depth")):
            depth = blank(r[key])
            insert(con, "support_layer", {
                "borehole_id": bid, "definition": definition, "depth_m": depth, "reached": int(depth is not None),
                "max_spt_m": r["max_spt_m"],
                "soft_below": r["soft_below50"] if definition == "n50_first" and depth is not None else None})


def load_grid(con):
    grid = json.loads((ROOT / "release" / "grid.json").read_text(encoding="utf-8"))
    summ = json.loads((ROOT / "release" / "grid_summary.json").read_text(encoding="utf-8"))
    version = grid["model_version"]
    insert(con, "model_versions", {"model_version": version, "created_at": summ.get("作った日"),
                                   "description": grid.get("note"), "n_train": summ.get("学習の孔（届いた）")})
    for values in grid["rows"]:
        insert(con, "grid_predictions", {"model_version": version, **dict(zip(grid["columns"], values))})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "derived" / "boring.db")
    ap.add_argument("--grid-only", action="store_true")
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.out.with_name(a.out.name + ".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
        for s in SOURCES:
            insert(con, "sources", dict(zip(("source_id", "name", "attribution"), s)))
        if not a.grid_only:
            sites = {}
            for name in ("sites.csv", "sites_wide.csv"):
                for s in read_csv(ROOT / "data" / "derived" / name):
                    if s["site"] in sites:
                        raise ValueError(f"孔の ID が重なっている: {s['site']}")
                    sites[s["site"]] = s
            load_city(con, sites)
            load_kuni(con, sites, "kuni", "kunijiban")
            load_kuni(con, sites, "kuni_wide", "kunijiban_wide")
            apply_corrections(con, ROOT / "db" / "corrections.csv")
            check_city(con)
            build_support_layer(con)
        load_grid(con)
        con.commit()
        for t in ("boreholes", "layers", "spt", "support_layer", "corrections", "grid_predictions"):
            print(t, con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    finally:
        con.close()
    os.replace(tmp, a.out)
    print(a.out)


if __name__ == "__main__":
    main()
