"""E50 の比べ：足した孔を学習に入れた（with）と抜いた（without）で、答え合わせの地点を分けて MAE を出す。
使い方: uv run python experiments/E50_more_city/report.py → results/compare.json
数えるもの: data/exp/E50/{with,without}/preds.csv の、支持層に届いた地点（reached=1）の |pred - z| の平均。
  分け方ごと（場所 5×5、区 7）、全回の平均。「もとからの地点」= holdout_added.csv に無い地点、「足した地点」= ある地点。
  同じ地点が両方の run で同じ組に入る（folds は同じ）ので、差は対で見る（地点ごとの差の平均と、良くなった地点の割合）。
"""
import csv, json
from pathlib import Path
import numpy as np
E = Path(__file__).resolve().parent
ROOT = E.parents[1]
ADDED = {r["site"] for r in csv.DictReader((ROOT / "experiments/lib/holdout_added.csv").open(encoding="utf-8"))}
P = {n: list(csv.DictReader((ROOT / f"data/exp/E50/{n}/preds.csv").open(encoding="utf-8"))) for n in ("with", "without")}
out = {}
for split in ("spatial", "ward"):
    key = lambda r: (r["seed"], r["site"])  # noqa: E731
    a = {key(r): r for r in P["with"] if r["split"] == split and r["reached"] == "1"}
    b = {key(r): r for r in P["without"] if r["split"] == split and r["reached"] == "1"}
    ks = sorted(set(a) & set(b))
    for grp, sel in (("もとからの地点", lambda k: k[1] not in ADDED), ("足した地点", lambda k: k[1] in ADDED), ("全体", lambda k: True)):
        kk = [k for k in ks if sel(k)]
        ea = np.array([abs(float(a[k]["pred"]) - float(a[k]["z"])) for k in kk])
        eb = np.array([abs(float(b[k]["pred"]) - float(b[k]["z"])) for k in kk])
        out.setdefault(split, {})[grp] = {"数（地点×回）": len(kk), "地点": len({k[1] for k in kk}),
                                         "MAE 入れた": round(ea.mean(), 3), "MAE 抜いた": round(eb.mean(), 3),
                                         "差（入れた−抜いた）": round((ea - eb).mean(), 3),
                                         "良くなった割合": round(float((ea < eb - 1e-9).mean()), 3), "悪くなった割合": round(float((ea > eb + 1e-9).mean()), 3)}
(E / "results" / "compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
for s, g in out.items():
    for n, v in g.items():
        print(s, n, v)
