"""E54：柱状図の度分秒の欄に 10 進で書かれていた 13 孔の位置を直すと、誤差は下がるか（2026-12-25）。
after   直した表（data/derived、dev に 6 孔増える）
before  直す前の表（data/derived/_before_decimal_20261225、増える 6 孔は無い）
作り: E51/nb_t_g と同じ 68 項目の LightGBM 1 つ、支持層の定義 n50c3、spatial 5 回。
組分け: どちらも after の表で作った組を使う（同じ地点は同じ組）。比べるのは両方にある答え合わせの地点（report.py）。
使い方: GBM_JOBS=3 uv run python experiments/E54_fix_coords/run.py --only after"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
import runner  # noqa: E402
from cli import main  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
NEW, OLD = common.D, common.D / "_before_decimal_20261225"


def go(name):
    base = common.load(target="n50c3"); real = common.folds
    G = {s: dict(zip([r["site"] for r in base], real(base, "spatial", s))) for s in range(5)}
    if name == "before": common.D = OLD
    rows = common.load(target="n50c3"); proj = {s: {r["project"]: G[s][r["site"]] for r in base} for s in G}
    # before だけにある地点（直した後に標高のずれで外れたもの）は同じ工事の組に置く
    runner.folds = lambda rs, kind, seed: np.array([G[seed].get(r["site"], proj[seed].get(r["project"], -1)) for r in rs])
    F = [(OLD if name == "before" else NEW) / f for f in ("terrain_features.csv", "gsj_features_r20_xp.csv", "gsj_features_r20_hdep_xp.csv")]
    print(name, len(rows), "地点", flush=True)
    X, cols = load_extra(F, rows)
    runner.run("E54", name, gbm2_model(X, cols), ("spatial",), "all", {"表": name, "支持層の定義": "n50c3"}, F, rows)


if __name__ == "__main__":
    main({n: (lambda n=n: go(n)) for n in ("before", "after")})
