"""テスト用の地点（holdout）を 1 回だけ決めて固定する（2026-12-15、ユーザーの指示「テスト用のデータは作成するようにしてください」）。

使い方: uv run python experiments/lib/holdout.py          （experiments/lib/holdout_sites.csv が既にあれば止まる）
出力:   experiments/lib/holdout_sites.csv（site, part = dev / test。コミットする）
        experiments/lib/holdout_summary.json（数と分布）

なぜ: 第 2 期は実験を数十回回す。同じ交差検証の成績で何度も選ぶと、その分け方に合わせて選びすぎた成績になる。
  そこで、実験では一度も見ない地点を先に取り分け、期の終わりにだけ答え合わせする。
決め方（交差検証の分け方 common.folds の spatial と同じ単位）:
  1. sites.csv の use=1 の地点（標高のずれで外した地点も含む。あとで学習に戻しても側が決まっているように）を
     1 km 四方のブロックに分ける（起点は乱数、seed = 20261215。交差検証の seed 0〜4 とは別）。
  2. 同じ工事（project）の孔は、その工事の最初の孔（sites.csv の順）が入るブロックに寄せる（交差検証と同じ）。
     そのため、周りの市町の孔でも test の工事に入れば test になり、学習に使わない。
  3. 寄せた後のブロックを、答え合わせできる地点の多い区に割り当てる。区ごとに、ブロックを乱数の順に test に入れ、
     その区の「福岡市内・届いた・標高のずれなし」の地点の 20% の 95% に届いたら止める。入れると 20% の 110% を超える
     ブロックは飛ばす（区ごとにおよそ 20% にそろえる）。
テストの答え合わせ: test のうち福岡市内・支持層に届いた・標高のずれなしの地点。学習は dev の地点だけ。
  テストを回すのは期の節目だけで、回すたびに experiments/TEST_LOG.md に 1 行残す（runner.run が書く）。
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KX, KY, LAT0, LON0, D, wards  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "holdout_sites.csv"
SEED, FRAC = 20261215, 0.20


def main():
    if OUT.exists():
        sys.exit(f"{OUT} は既にある。テスト用の地点は作り直さない（作り直すと、それまでの実験でテストを見たことになる）")
    rows = [r for r in csv.DictReader((D / "sites.csv").open(encoding="utf-8")) if r["use"] == "1"]
    W = wards()
    rng = np.random.default_rng(SEED)
    ox, oy = rng.uniform(0, 1, 2)
    for r in rows:
        x, y = (float(r["lon"]) - LON0) * KX, (float(r["lat"]) - LAT0) * KY
        r["block"] = (math.floor(x + ox), math.floor(y + oy))
        pt = Point(float(r["lon"]), float(r["lat"]))
        r["ward"] = next((n for n, g in W if g.contains(pt)), "")
        r["evalable"] = r["in_city"] == "1" and r["n50_reached"] == "1" and r["flag_elev"] != "1"
    # 同じ工事の孔を、その工事の最初の孔のブロックに寄せる（交差検証と同じ）。寄せた後のブロックで数えて選ぶ
    first = {}
    for r in rows:
        first.setdefault(r["project"], r["block"])
    for r in rows:
        r["eblock"] = first[r["project"]]
    bw, bn = defaultdict(Counter), Counter()
    for r in rows:
        if r["evalable"]:
            bw[r["eblock"]][r["ward"]] += 1
            bn[r["eblock"]] += 1
    by_ward = defaultdict(list)
    for b, c in sorted(bw.items()):
        by_ward[c.most_common(1)[0][0]].append(b)
    need = Counter(r["ward"] for r in rows if r["evalable"])
    test_blocks = set()
    for w in sorted(by_ward):
        blocks = by_ward[w]
        order = rng.permutation(len(blocks))
        got, target = 0, FRAC * need[w]
        for i in order:
            if got >= 0.95 * target:
                break
            if got + bn[blocks[i]] > 1.1 * target:  # 大きいブロックで 20% を超えすぎないように飛ばす
                continue
            test_blocks.add(blocks[i])
            got += bn[blocks[i]]
    for r in rows:
        r["part"] = "test" if r["eblock"] in test_blocks else "dev"
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["site", "part"])
        for r in sorted(rows, key=lambda r: r["site"]):
            w.writerow([r["site"], r["part"]])

    ev = [r for r in rows if r["evalable"]]
    def depth_q(rs):
        z = np.array([float(r["n50_depth_m"]) for r in rs])
        return {"中央値": round(float(np.median(z)), 2), "25%": round(float(np.quantile(z, .25)), 2), "75%": round(float(np.quantile(z, .75)), 2)}
    summ = {
        "定義": __doc__.strip(),
        "seed": SEED, "割合の目安": FRAC,
        "use=1 の地点": len(rows),
        "test の地点（全部）": sum(r["part"] == "test" for r in rows),
        "答え合わせできる地点（市内・届いた・標高のずれなし）": {"dev": sum(r["part"] == "dev" for r in ev), "test": sum(r["part"] == "test" for r in ev)},
        "区ごとの答え合わせできる地点（dev / test）": {w: [sum(r["part"] == "dev" and r["ward"] == w for r in ev), sum(r["part"] == "test" and r["ward"] == w for r in ev)] for w in sorted(need)},
        "支持層の深さの分布（m）": {"dev": depth_q([r for r in ev if r["part"] == "dev"]), "test": depth_q([r for r in ev if r["part"] == "test"])},
        "出どころごと（dev / test）": {s: [sum(r["part"] == "dev" and r["src"] == s for r in ev), sum(r["part"] == "test" and r["src"] == s for r in ev)] for s in ("city", "kuni")},
        "test のブロック": len(test_blocks),
        "dev と test の両方に孔がある工事": sum(1 for p in {r["project"] for r in rows} if len({r["part"] for r in rows if r["project"] == p}) > 1),
    }
    (HERE / "holdout_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "定義"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
