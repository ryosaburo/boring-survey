"""計算した PL が、2005 年福岡県西方沖地震の記録と合うかを確かめる。
記録: 地盤工学会の報告（2005-04-08）図−6.1 の噴砂の地点（obs2005.json）と、図−6.2 の「踏査して痕跡が無かった」中心部の範囲（下の INLAND、図から読み取り ±50 m ほど）。
比べる孔: 福岡市内。噴砂あり = 噴砂の地点から 200 m 以内、痕跡なし = INLAND の中。震度 0.28 は同じ地震の観測の最大（K-NET 福岡 NS 275.5 gal、建築研究所の速報）。
数: PL の中央値、PL > 5・> 15 の割合、AUC（ありの孔の PL が、なしの孔より大きい確率。同点は 0.5）。
  同じ工事の孔は似るので、AUC の 95% 区間は工事で復元抽出する（2,000 回）。
  「埋立地の中」だけでも、噴砂から 200 m 以内と 400 m より遠い孔を比べる（場所の違いでなく計算が効いているかを見る。噴砂の無い所が全部踏査されたかは分からない）。
使い方: uv run python experiments/E52_liquefaction/check2005.py → check2005.json"""
import csv, json, sqlite3
from pathlib import Path
import numpy as np
from scipy.stats import rankdata
H = Path(__file__).resolve().parent
INLAND = [(33.5842, 33.5926, 130.3854, 130.3969), (33.5801, 33.5842, 130.3892, 130.4008)]


def auc(p, n):
    r = rankdata(np.r_[p, n]); return (r[:len(p)].sum() - len(p) * (len(p) + 1) / 2) / (len(p) * len(n))


def main():
    R = [r for r in csv.DictReader((H / "pl.csv").open(encoding="utf-8")) if r["city"] == "1"]
    con = sqlite3.connect(H.parents[1] / "data/derived/boring.db"); proj = dict(con.execute("select borehole_id, project_key from boreholes"))
    O = np.array(json.loads((H / "obs2005.json").read_text(encoding="utf-8"))["点"])
    la, lo = (np.array([float(r[k]) for r in R]) for k in ("lat", "lon")); pj = np.array([proj[r["id"]] or r["id"] for r in R])
    d = np.hypot((la[:, None] - O[:, 0]) * 110950, (lo[:, None] - O[:, 1]) * 92700).min(1)
    inl = np.any([(la >= a) & (la <= b) & (lo >= c) & (lo <= e) for a, b, c, e in INLAND], 0)
    T = {r["site"]: r for r in csv.DictReader((H.parents[1] / "data/derived/terrain_features.csv").open(encoding="utf-8"))}
    fill = np.array([float(T.get(r["id"], {}).get("lfa_盛土地・埋立地") or 0) == 1 for r in R]); known = np.array([r["id"] in T for r in R])
    pos = d <= 200; far = d > 400
    out = {"定義": __doc__, "結果": {}}; rng = np.random.default_rng(0)
    G = {"噴砂から 200 m 以内": pos, "踏査で痕跡なし（中心部）": inl, "埋立地で噴砂から 400 m より遠い": fill & far & ~inl & (la > 33.575), "市内のそれ以外": ~pos & ~inl & far}
    for k in ("pl_0.20", "pl_0.28", "pl_0.28_fc_low", "pl_0.28_fc_high"):
        v = np.array([float(r[k]) for r in R]); o = {}
        for g, m in G.items():
            o[g] = {"孔": int(m.sum()), "工事": len(set(pj[m])), "PL の中央値": round(float(np.median(v[m])), 1), "PL>5": round(float((v[m] > 5).mean()), 2), "PL>15": round(float((v[m] > 15).mean()), 2)}
        for name, n in (("痕跡なし（中心部）", inl), ("埋立地で遠い", G["埋立地で噴砂から 400 m より遠い"]), ("市内のそれ以外", G["市内のそれ以外"])):
            P, N = sorted(set(pj[pos])), sorted(set(pj[n])); ip = {q: np.where(pos & (pj == q))[0] for q in P}; iq = {q: np.where(n & (pj == q))[0] for q in N}
            bs = [auc(v[np.concatenate([ip[P[j]] for j in rng.integers(0, len(P), len(P))])], v[np.concatenate([iq[N[j]] for j in rng.integers(0, len(N), len(N))])]) for _ in range(2000)]
            o[f"AUC：噴砂あり 対 {name}"] = [round(float(auc(v[pos], v[n])), 3)] + [round(float(x), 3) for x in np.percentile(bs, [2.5, 97.5])]
        out["結果"][k] = o
    out["地形の分類がある孔"] = int(known.sum())
    (H / "check2005.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, o in out["結果"].items(): print(k); [print("   ", a, b) for a, b in o.items()]
    # 痕跡なしの中心部で PL が大きい孔
    v = np.array([float(r["pl_0.28"]) for r in R])
    for i in np.where(inl)[0][np.argsort(-v[inl])][:8]: print(R[i]["id"], la[i], lo[i], v[i], R[i]["gw_m"], R[i]["target_m"], pj[i][:30])


if __name__ == "__main__":
    main()
