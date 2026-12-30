"""holdout_sites.csv に無い地点（あとから位置が付いた孔）を、dev / test のどちらかに足す（holdout.py は作り直さない）。

使い方: uv run python experiments/lib/holdout_add.py
決め方: 一番近い、既に側が決まっている地点と同じ側にする（holdout.py は 1 km 四方のブロックごとに側を決めたので、
        近い地点と同じ側にすれば、ほぼ同じブロックの側になる）。同じ工事の孔がすでにあれば、その工事の側にする。
記録: 足した行は holdout_added.csv（site, part, 近い地点, 距離 km, 日付）にも書く。
2026-12-22: 福岡市の柱状図のうち、施設名・住所から位置を付けた孔（db/coords_manual.csv）を足した。
"""
import csv
import datetime
import math
from pathlib import Path

LIB = Path(__file__).resolve().parent
D = LIB.parents[1] / "data" / "derived"


def main():
    S = {r["site"]: r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8"))}
    H = {r["site"]: r["part"] for r in csv.DictReader((LIB / "holdout_sites.csv").open(encoding="utf-8"))}
    proj = {}
    for s, p in H.items():
        if s in S:
            proj.setdefault(S[s]["project"], p)
    new = [s for s, r in S.items() if r["use"] == "1" and s not in H]
    known = [s for s in H if s in S and S[s]["lat"]]
    out = []
    for s in new:
        la, lo = float(S[s]["lat"]), float(S[s]["lon"])
        dist = lambda t: math.hypot((float(S[t]["lat"]) - la) * 110.95, (float(S[t]["lon"]) - lo) * 92.7)  # noqa: E731
        t = min(known, key=dist)
        part = proj.get(S[s]["project"], H[t])
        out.append([s, part, t, round(dist(t), 3), datetime.date.today().isoformat()])
    with (LIB / "holdout_sites.csv").open("a", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows([[s, p] for s, p, *_ in out])
    f = LIB / "holdout_added.csv"
    first = not f.exists()
    with f.open("a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if first:
            w.writerow(["site", "part", "nearest_site", "nearest_km", "added_at"])
        w.writerows(out)
    print("足した", len(out), {p: sum(1 for o in out if o[1] == p) for p in ("dev", "test")})


if __name__ == "__main__":
    main()
