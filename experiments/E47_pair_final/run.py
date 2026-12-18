"""E47：テストの前に最後の候補を決める（基準 E42/all_iv、支持層 = n50c3）。

E44 の結果: 区間は spread（5 孔の推定のばらつきで幅を変える）が区で 0.728、spatial 0.79（E42/all_iv は 0.644・0.807）。
E46 の結果: log(1 + 深さ) の差を学ぶと spatial 3.80〜3.81（5/5）。浅い地点の推定が良くなり、30 m 以上は 8.86 → 9.5〜9.7 に上がった。
run（学習 = 全地点、区間はどれも E44 の spread）:
  log_nl7_sp  log の差、葉 7・木 800
  lin_sp      深さの差（E42/all_iv と同じ推定。区間だけ spread）
  mix_sp      上の 2 つの推定の平均（ばらつきも平均）
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E39_change_feats"))
from cli import main  # noqa: E402
from common import D  # noqa: E402
from runner import run  # noqa: E402

import importlib.util  # noqa: E402


def _mod(name, rel):
    s = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


e41 = _mod("e41", "E41_pairwise/run.py")
e44 = _mod("e44", "E44_pair_interval/run.py")
from run import FILES  # noqa: E402  (E39)

CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E42/all_iv"}


def go(name, kws):
    rows, X, cols, is_w, is_f, aux = e41.setup()
    pms = [e41.pair_model(X, cols, aux, **kw) for kw in kws]

    def pm(c, tr, te):
        outs = [p(c, tr, te) for p in pms]
        return {"pred": np.mean([o["pred"] for o in outs], 0), "spread": np.mean([o["spread"] for o in outs], 0)}
    run("E47", name, e44.with_interval(pm, "spread"), e41.SPLITS, "all", dict(CFG, モデル="ペア（差を学ぶ）、学習 = 全地点、区間 = spread", 設定=str(kws)),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


LOG7 = dict(tgt="log", nl=7, ne=800)
RUNS = {"log_nl7_sp": lambda: go("log_nl7_sp", [LOG7]), "lin_sp": lambda: go("lin_sp", [{}]),
        "mix_sp": lambda: go("mix_sp", [{}, LOG7])}

if __name__ == "__main__":
    main(RUNS)
