"""E35：分け方ごとの MAE とリークの割合を 1 つの表にする。
入力: results/avg3_*/results.json、experiments/E34_restore_flag/results/avg3_xp/results.json（工事＋ブロック）、results/tokyo.json
リークの割合: 答え合わせの (回, 地点)（届かなかった地点も含む 3,100）のうち、同じ工事の孔が学習の組にある割合と、50 m 以内に学習の孔がある割合。
出力: results/summary.json"""
import json
from pathlib import Path

H = Path(__file__).resolve().parent
RUNS = [("ランダム", H / "results/avg3_random/results.json", "random"),
        ("ブロックだけ", H / "results/avg3_block/results.json", "spatial_point"),
        ("工事だけ", H / "results/avg3_project/results.json", "project"),
        ("工事＋ブロック（今）", H.parents[0] / "E34_restore_flag/results/avg3_xp/results.json", "spatial")]
out = {"定義": __doc__, "分け方": {}}
for lab, p, k in RUNS:
    d = json.loads(p.read_text(encoding="utf-8"))
    s, lk = d["成績"][k]["全体"], d["リークの数（全回・全組の合計）"][k]
    out["分け方"][lab] = {"MAE": s["MAE"], "RMSE": s["RMSE"], "80% 区間": s["80% 区間に入った割合"]["平均"],
                        "同じ工事の孔が学習にある割合": round(lk["same_project"] / lk["n_test"], 3),
                        "50 m 以内に学習の孔がある割合": round(lk["within_50m"] / lk["n_test"], 3)}
out["東京の条件"] = {k: v for k, v in json.loads((H / "results/tokyo.json").read_text(encoding="utf-8")).items() if k != "定義"}
(H / "results/summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in out["分け方"].items():
    print(k, v)
