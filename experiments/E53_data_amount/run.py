"""E53：学習の柱状図の数を減らすと誤差がどう変わるか（増やしたときの見込みを外挿するための曲線。2026-12-25）。
特徴・モデルは E51/nb_t_g と同じ 68 項目の LightGBM 1 つ。学習の側だけを、工事ごとに抜き出して frac に減らす（答え合わせの地点は同じ）。
分け方は spatial の先頭 2 回（seed 0・1。時間を抑えるため）。抜き出しは組ごとに乱数を固定。
使い方: GBM_JOBS=2 uv run python experiments/E53_data_amount/run.py --only f25"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
common.SPLITS["spatial"]["reps"] = 2
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import load_extra  # noqa: E402
from gbm2 import gbm2_model  # noqa: E402
from runner import run  # noqa: E402
F = [D / "terrain_features.csv", D / "gsj_features_r20_xp.csv", D / "gsj_features_r20_hdep_xp.csv"]


def go(frac):
    rows = load(target="n50c3"); X, cols = load_extra(F, rows); inner = gbm2_model(X, cols)

    def model(c, tr, te):
        rng = np.random.default_rng(int(te.sum()) % 2**31); P = np.unique(c.proj[tr])
        keep = set(rng.permutation(P)[:max(5, round(len(P) * frac))]); t = np.array([i for i in tr if c.proj[i] in keep])
        c.train_all = np.array([i for i in c.train_all if c.proj[i] in keep]); print("学習", len(t), flush=True)
        return inner(c, t, te)
    run("E53", f"f{int(frac * 100)}", model, ("spatial",), "all", {"支持層の定義": "n50c3", "学習の工事の割合": frac, "回": 2}, F, rows)


if __name__ == "__main__":
    main({f"f{int(f * 100)}": (lambda f=f: go(f)) for f in (0.12, 0.25, 0.5, 1.0)})
