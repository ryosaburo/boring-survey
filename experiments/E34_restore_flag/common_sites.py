"""E34：表を直す前（E32/best_xp、E30/avg3_xp）と後（E34 の同じ作り）を、前後どちらにもある答え合わせの地点だけで比べる。
組の割り当ては地点が 5 増えたことで変わりうるので、目安の値。spatial の 5 回の (回, 地点) で、両方にあるものの MAE。
出力: results/common_sites.json"""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def preds(run):
    out = {}
    for r in csv.DictReader((ROOT / "data/exp" / run / "preds.csv").open(encoding="utf-8")):
        if r["split"] == "spatial" and r["reached"] == "1":
            out[(r.get("seed") or r.get("rep") or r.get("fold_seed"), r["site"])] = abs(float(r["pred"]) - float(r["z"]))
    return out


res = {"定義": __doc__}
for old, new in [("E32/best_xp", "E34/best_xp"), ("E30/avg3_xp", "E34/avg3_xp")]:
    a, b = preds(old), preds(new)
    k = sorted(set(a) & set(b))
    sites = {s for _, s in k}
    ch = [s for s in sites]
    res[f"{old} → {new}"] = {"(回, 地点)": len(k), "地点": len(sites), "前の MAE": round(sum(a[x] for x in k) / len(k), 3),
                             "後の MAE": round(sum(b[x] for x in k) / len(k), 3)}
(Path(__file__).parent / "results/common_sites.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k != "定義"}, ensure_ascii=False, indent=1))
