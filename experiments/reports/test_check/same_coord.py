"""座標が同じ（1 m 以内）2 本の支持層の深さが違うのはなぜか。差の大きい順に並べ、位置の出どころと地面の標高の差を見る。
対象: dev の福岡市内、支持層（n50c3）に届いた地点。使い方: uv run python experiments/reports/test_check/same_coord.py"""
import json, sqlite3, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R / "lib"))
from common import load  # noqa: E402
con = sqlite3.connect(R.parent / "data/derived/boring.db"); Q = dict(con.execute("select borehole_id, pos_quality from boreholes"))
S = [r for r in load(target="n50c3") if r["reached"] and r["in_city"]]; f = lambda r: float(r["elev_m"]) if r["elev_m"] != "" else np.nan
L = []
for i, a in enumerate(S):
    for b in S[i + 1:]:
        if np.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 0.001:
            L.append(dict(a=a["site"], b=b["site"], 工事=a["project"], 深さの差=round(abs(a["z"] - b["z"]), 2), 地面の標高の差=round(abs(f(a) - f(b)), 2), 支持層の標高の差=round(abs((f(a) - a["z"]) - (f(b) - b["z"])), 2), 位置=[Q.get(a["site"]), Q.get(b["site"])]))
L.sort(key=lambda r: -r["深さの差"]); m = lambda k: round(float(np.nanmean([r[k] for r in L])), 2)
o = {"定義": __doc__, "組": len(L), "工事": len({r["工事"] for r in L}), "深さの差の平均": m("深さの差"), "支持層の標高の差の平均": m("支持層の標高の差"), "地面の標高が 0.3 m 以上違う組": sum(r["地面の標高の差"] >= 0.3 for r in L), "一覧": L}
Path(__file__).with_suffix(".json").write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: v for k, v in o.items() if k not in ("定義", "一覧")}); [print(r) for r in L[:14]]
