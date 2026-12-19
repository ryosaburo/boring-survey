"""E40：推定が近くの平均へ寄る（深い所を浅く、浅い所を深く推定する）のを直す方法と、近い孔の N 値の深さ方向の形を足す
（基準 E38/avg3_xp、支持層 = n50c3）。

経緯: 2026-12-17 ユーザー「じゃんじゃん実験しなさい」。E39 で特徴を足しても 30 m 以上（10.9 m）と 5 m 未満（5.3 m）の誤差は下がらなかった。
run（どれも E38/avg3_xp の作り。3 つのモデルそれぞれに同じ変更を入れる。決まりは lib/gbm2.py の gbm2_model の説明）:
  post_lin   内側の交差検証の推定で 本当 ≒ a + b·推定 を当てはめて最後の推定を伸ばす
  post_iso   同じく単調な対応（isotonic）で直す
  post_band  距離の帯ごとに、推定と近い 16 孔の重み付き平均を合わせる（250 m 以内では重み付き平均の MAE が低かったため）
  mono       近い孔の深さの列に対する単調制約
  wdeep1     25 m より深い学習の行の重みを 2 に
  prof       近い 5 孔の N 値の形（深さ 2〜40 m の 10 点、軟らかい層の厚さ、10 m までの平均 N 値）の重み付き平均
  profn      一番近い孔の N 値の形
  prof_lin   prof + post_lin
  prof_band  prof + post_band
使い方: GBM_JOBS=6 uv run python experiments/E40_shrink_profile/run.py --only post_lin
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E39_change_feats"))
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm2 import PROF, gbm2_model  # noqa: E402
from run import FILES, FILES_DEM, SPLITS, T, aux_of  # noqa: E402  (E39 の定義をそのまま使う)
from runner import run  # noqa: E402
from wide import load_extra_wide, load_wide  # noqa: E402

CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E38/avg3_xp"}


def prof_of(rows):
    P = {r["site"]: r for r in csv.DictReader((D / "spt_profile.csv").open(encoding="utf-8"))}
    f = lambda v: float(v) if v not in ("", None) else np.nan  # noqa: E731
    return np.array([[f(P.get(r["site"], {}).get(k)) for k in PROF] for r in rows])


def avg3(name, note, groups=(), **kw):
    rows = load(flag="train", target=T) + load_wide(target=T)
    X, cols = load_extra_wide(FILES, rows)
    Xd, _ = load_extra_wide(FILES_DEM, rows)
    is_w = np.array([r["site"].startswith("kuniw_") for r in rows])
    is_f = np.array([bool(r["flag"]) for r in rows]) & ~is_w
    X[is_f] = Xd[is_f]
    aux = aux_of(rows)
    aux["prof"] = prof_of(rows)
    inner = gbm2_model(X, cols, groups=groups, aux=aux, **kw)
    parts = [~is_f & ~is_w, ~is_w, ~is_f]

    def model(c, tr, te):
        outs = [inner(c, tr[m[tr]], te) for m in parts]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "lo": np.mean([o["lo"] for o in outs], 0),
                "hi": np.mean([o["hi"] for o in outs], 0), "importance": outs[0]["importance"], "params": [o["params"] for o in outs]}
    run("E40", name, model, SPLITS, "all", dict(CFG, 変更=note, groups=list(groups), **{k: str(v) for k, v in kw.items()}),
        FILES + FILES_DEM[1:2] + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv", D / "spt_profile.csv"], rows)


RUNS = {
    "post_lin": lambda: avg3("post_lin", "本当 ≒ a + b·推定 で伸ばす", post="lin"),
    "post_iso": lambda: avg3("post_iso", "isotonic で直す", post="iso"),
    "post_band": lambda: avg3("post_band", "距離の帯ごとに idw16 と合わせる", post="band"),
    "mono": lambda: avg3("mono", "z_mean5・idw16 に単調制約", mono=True),
    "wdeep1": lambda: avg3("wdeep1", "25 m より深い行の重み 2", wdeep=1.0),
    "prof": lambda: avg3("prof", "近い 5 孔の N 値の形", groups=("prof",)),
    "profn": lambda: avg3("profn", "一番近い孔の N 値の形", groups=("profn",)),
    "prof_lin": lambda: avg3("prof_lin", "prof + post_lin", groups=("prof",), post="lin"),
    "prof_band": lambda: avg3("prof_band", "prof + post_band", groups=("prof",), post="band"),
}

if __name__ == "__main__":
    main(RUNS)
