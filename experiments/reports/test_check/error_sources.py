"""今のモデルの誤差が、何で決まっているかを分ける（交差検証 E50/with、福岡市内の dev。テストは使わない）。
地点ごとに 5 回の推定の誤差の絶対値を平均してから、次で分けて平均する（m）:
  位置の質  pos_quality（written 柱状図の座標 / address 住所から / manual 手入力）、ほかの孔と同じ座標（1 m 以内）か
  密度      500 m 以内の、違う工事の dev の地点（届いた、市内と周り）の数
  定義      n50（初めて N 50）と n50c3 の差（m）が 0 か、それより大きいか
使い方: uv run python experiments/reports/test_check/error_sources.py"""
import collections, csv, json, sqlite3, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R / "lib"))
from common import load  # noqa: E402
e = collections.defaultdict(list)
for r in csv.DictReader((R.parent / "data/exp/E50/with/preds.csv").open(encoding="utf-8")):
    if r["split"] == "spatial" and r["reached"] == "1": e[r["site"]].append(float(r["pred"]) - float(r["z"]))
A = {r["site"]: r for r in load(target="n50c3") if r["reached"]}; A0 = {r["site"]: r["z"] for r in load(target="n50") if r["reached"]}
con = sqlite3.connect(R.parent / "data/derived/boring.db"); Q = dict(con.execute("select borehole_id, pos_quality from boreholes"))
S = [s for s in e if s in A]; X = np.array([[r["x"], r["y"]] for r in A.values()]); P = np.array([r["project"] for r in A.values()]); K = list(A)
err = np.array([np.mean(np.abs(e[s])) for s in S]); z = np.array([A[s]["z"] for s in S])
D = np.array([np.hypot(*(X - [A[s]["x"], A[s]["y"]]).T) for s in S]); oth = np.array([P != A[s]["project"] for s in S])
self_ = np.array([[k == s for k in K] for s in S])
dup = ((D < 0.001) & ~self_).any(1); n5 = ((D < 0.5) & oth).sum(1)
gap = np.array([A[s]["z"] - A0.get(s, A[s]["z"]) for s in S]); pq = np.array([Q.get(s) or "" for s in S]); src = np.array([s.split("_")[0] for s in S])
out = {"定義": __doc__}
def put(k, m):
    if m.sum(): out[k] = dict(地点=int(m.sum()), MAE=round(float(err[m].mean()), 2), 中央=round(float(np.median(err[m])), 2), 深さの標準偏差=round(float(z[m].std()), 1)); print(k, out[k])
put("全体", err > -1)
for q in sorted(set(pq)): put(f"位置 {q}", pq == q)
put("ほかの孔と同じ座標", dup); put("同じ座標の孔が無い", ~dup)
for a, b in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 999)): put(f"500 m 以内 {a}〜{b - 1} 地点", (n5 >= a) & (n5 < b))
put("n50 = n50c3", gap <= 0.01); put("n50 より n50c3 が深い", gap > 0.01)
for s in sorted(set(src)): put(f"データ {s}", src == s)
s = np.sort(err)[::-1]; out["誤差の大きい 10% の地点が占める割合"] = round(float(s[:len(s) // 10].sum() / s.sum()), 3); print(out["誤差の大きい 10% の地点が占める割合"])
Path(__file__).with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
