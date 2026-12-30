"""同じ現場で 1 本掘ったあとなら、2 本目の支持層の深さはどれだけ当たるか（交差検証 E50/with、福岡市内の dev）。
組: 同じ工事で、位置が 10〜100 m 離れた 2 本（座標が同じ組は、位置が付け直しのことがあるので除く）。1 本目 a、2 本目 b を入れ替えて両方数える。
推定（b の深さ）: モデルだけ / a の深さをそのまま / モデル＋a での外れ × w（w = 0.5, 0.75, 1）。モデルの値は a も b も学習に使っていない（同じ工事は同じ組）。
工事ごとに平均してから平均する（大きい工事に引きずられないように）。使い方: uv run python experiments/reports/test_check/after_first_hole.py"""
import collections, csv, json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R / "lib"))
from common import load  # noqa: E402
P = collections.defaultdict(list)
for r in csv.DictReader((R.parent / "data/exp/E50/with/preds.csv").open(encoding="utf-8")):
    if r["split"] == "spatial" and r["reached"] == "1": P[r["site"]].append(float(r["pred"]))
G = collections.defaultdict(list)
for r in load(target="n50c3"):
    if r["reached"] and r["site"] in P: G[r["project"]].append((r["x"], r["y"], r["z"], float(np.mean(P[r["site"]]))))
E = collections.defaultdict(list); np_ = 0
for g in G.values():
    e = collections.defaultdict(list)
    for a in g:
        for b in g:
            if a is not b and 10 <= np.hypot(a[0] - b[0], a[1] - b[1]) * 1000 < 100:
                e["モデルだけ"].append(abs(b[3] - b[2])); e["1 本目の深さをそのまま"].append(abs(a[2] - b[2]))
                for w in (0.5, 0.75, 1): e[f"モデル＋1 本目での外れ×{w}"].append(abs(b[3] + w * (a[2] - a[3]) - b[2]))
    if e: np_ += len(e["モデルだけ"]) // 2; [E[k].append(np.mean(v)) for k, v in e.items()]
out = {"定義": __doc__, "工事": len(E["モデルだけ"]), "組": np_, "MAE": {k: round(float(np.mean(v)), 2) for k, v in E.items()}, "工事ごとの MAE の中央値": {k: round(float(np.median(v)), 2) for k, v in E.items()}}
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print({k: v for k, v in out.items() if k != "定義"})
