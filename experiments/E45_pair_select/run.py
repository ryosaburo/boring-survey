"""E45：ペアのモデルの組にする孔を、近さだけでなく 5 m 標高の近さでも選ぶ（基準 E42/all_iv = E41/all、支持層 = n50c3）。

E41/all は学習の地点ごとに近い 5 孔と組む。台地と低地の境のように、近くても地形が違う孔が組に入ると差が大きくなる。
run（学習 = 全地点、ほかは E41/all と同じ。区間は付けない）:
  sim5      近い 20 孔の中から、距離の順位 + 標高の差の順位の和が小さい 5 孔
  sim5_c10  上を近い 10 孔の中から
  mix5      近い 3 孔 + 残りの近い 20 孔のうち標高の差が小さい 2 孔
  mix10     近い 5 孔 + 標高の差が小さい 5 孔（学習・推定とも 10 孔）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "E39_change_feats"))
from cli import main  # noqa: E402
from common import D  # noqa: E402
from runner import run  # noqa: E402

import importlib.util  # noqa: E402
_s = importlib.util.spec_from_file_location("e41", Path(__file__).resolve().parents[1] / "E41_pairwise/run.py")
e41 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(e41)
from run import FILES  # noqa: E402  (E39)

CFG = {"支持層の定義": "n50c3", "地点": "dev（E33 で直した表）", "基準": "E42/all_iv"}


def go(name, **kw):
    rows, X, cols, is_w, is_f, aux = e41.setup()
    pm = e41.pair_model(X, cols, aux, **kw)
    run("E45", name, pm, e41.SPLITS, "all", dict(CFG, モデル="ペア（差を学ぶ）、学習 = 全地点", **{k: str(v) for k, v in kw.items()}),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {"sim5": lambda: go("sim5", sel="sim"), "sim5_c10": lambda: go("sim5_c10", sel="sim", cand=10),
        "mix5": lambda: go("mix5", sel="mix"), "mix10": lambda: go("mix10", sel="mix", kt=10, kp=10)}

if __name__ == "__main__":
    main(RUNS)
