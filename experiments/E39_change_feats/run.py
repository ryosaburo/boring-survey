"""E39：地面を造り変えた所・深い所・支持層の下に軟らかい層がある所を捉える特徴を足す（基準 E38/avg3_xp、支持層 = n50c3）。

経緯: 2026-12-17 ユーザーの指示「今の航空写真と昔の航空写真の差分といった、過去と今のデータの差分や新しい特徴量をバンバン考えて実装」。
      誤差は 30 m より深い地点（平均 10.6 m 浅く推定）と 5 m より浅い地点（5.3 m 深く推定）、支持層の下に軟らかい層がある孔
      （MAE 4.86、ない孔 4.09）で大きい（experiments/reports/model_explain/numbers.json）。
run（どれも E38/avg3_xp の作りに列を足すだけ。組・答え合わせの地点は同じ）:
  photo     空中写真の新旧の差（features/aerial_change.py の全列）
  photo_s   その中の一番古い写真との差だけ（corr_old・dedge_old・dflat_old・corr_old_100・flat_now・edge_now）
  fill      近い地点の孔口標高 − 今の 5 m 標高（盛土・切土）と調査の年（gbm2 の fill）
  trend     近い 8 地点の深さ・支持層の標高の平面を延ばした値（gbm2 の trend）
  ext       近い地点の深さの最大・最小・75% 点・30 m より深い割合（gbm2 の ext）
  n50f      近い地点の「N 値 50 に初めて達した深さ」と今の定義との差（gbm2 の n50f）
  nb_all    fill + trend + ext + n50f
  combo     1 回目で 4/5 以上下がった trend と photo_s に、fill を足したもの（結果を見てから決めた組み合わせ）
使い方: GBM_JOBS=6 uv run python experiments/E39_change_feats/run.py --only photo
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

T = "n50c3"
SPLITS = ("spatial", "ward")
TF = D / "terrain_features.csv"
FILES = [TF, D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]
FILES_DEM = [TF, D / "gsj_features_r20_dem.csv", D / "gsj_features_r20_hdep_xp.csv"]
AER = D / "aerial_change.csv"
SMALL = ["corr_old", "dedge_old", "dflat_old", "corr_old_100", "flat_now", "edge_now"]
CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E38/avg3_xp"}


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def aux_of(rows):
    """gbm2 の fill・trend・n50f に使う地点ごとの値（rows の順。福岡市・周り・広い範囲の行のどれも sites*.csv の列から）。"""
    dem = np.array([num(r["dem_m"]) if r["dem_m"] != "" else num(r["elev_m"]) for r in rows])
    fill = np.array([num(r["elev_m"]) - num(r["dem_m"]) if r.get("elev_local_bm") != "1" else np.nan for r in rows])
    year = np.array([num(r["survey_year"]) for r in rows])
    year[(year < 1900) | (year > 2030)] = np.nan
    n50 = np.array([num(r["n50_depth_m"]) if r["n50_reached"] == "1" else np.nan for r in rows])
    return {"dem": dem, "fill": fill, "year": year, "n50": n50}


def avg3(name, groups=(), extra=(), cols_keep=None, note=""):
    rows = load(flag="train", target=T) + load_wide(target=T)
    files, files_d = FILES + list(extra), FILES_DEM + list(extra)
    X, cols = load_extra_wide(files, rows)
    Xd, _ = load_extra_wide(files_d, rows)
    if cols_keep is not None:
        base_n = len(load_extra_wide(FILES, rows[:1])[1])
        keep = list(range(base_n)) + [i for i, c in enumerate(cols) if i >= base_n and c in cols_keep]
        X, Xd, cols = X[:, keep], Xd[:, keep], [cols[i] for i in keep]
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    inner = gbm2_model(X, cols, groups=groups, aux=aux_of(rows))
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E39", name, model, SPLITS, "all", dict(CFG, 足した特徴=note, 列の数=len(cols), groups=list(groups)),
        files + files_d[1:2] + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {
    "photo": lambda: avg3("photo", extra=[AER], note="空中写真の新旧の差（全列）"),
    "photo_s": lambda: avg3("photo_s", extra=[AER], cols_keep=SMALL, note="一番古い写真との差など 6 列"),
    "fill": lambda: avg3("fill", groups=("fill",), note="近い地点の盛土・切土と調査の年"),
    "trend": lambda: avg3("trend", groups=("trend",), note="近い地点の平面を延ばした深さ"),
    "ext": lambda: avg3("ext", groups=("ext",), note="近い地点の深さの最大・最小など"),
    "n50f": lambda: avg3("n50f", groups=("n50f",), note="近い地点の n50 と今の定義との差"),
    "nb_all": lambda: avg3("nb_all", groups=("fill", "trend", "ext", "n50f"), note="fill + trend + ext + n50f"),
    "combo": lambda: avg3("combo", groups=("fill", "trend"), extra=[AER], cols_keep=SMALL, note="trend + fill + photo_s"),
    "trend_s": lambda: avg3("trend_s", groups=("trend",), extra=[AER], cols_keep=SMALL, note="trend + photo_s"),
}

if __name__ == "__main__":
    main(RUNS)
