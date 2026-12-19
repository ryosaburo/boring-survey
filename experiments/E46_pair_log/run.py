"""E46：ペアのモデルで log(1 + 深さ) の差を学ぶ（基準 E42/all_iv = E41/all、支持層 = n50c3）。

E41/all は深さの差（m）を l1 で学ぶ。深い地点（30 m 以上）で浅く出る誤差が大きいので、比で学ぶと深い側に伸びるかを見る。
run（学習 = 全地点、ほかは E41/all と同じ。区間は付けない）:
  log       log(1 + 深さ) の差
  log_med   上を 5 孔の中央値で合わせる
  log_nl7   上を葉 7・木 800 で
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
    run("E46", name, pm, e41.SPLITS, "all", dict(CFG, モデル="ペア（差を学ぶ）、学習 = 全地点", **{k: str(v) for k, v in kw.items()}),
        FILES + [D / "sites_wide.csv", D / "spt_depths.csv", D / "spt_depths_wide.csv"], rows)


RUNS = {"log": lambda: go("log", tgt="log"), "log_med": lambda: go("log_med", tgt="log", comb="median"),
        "log_nl7": lambda: go("log_nl7", tgt="log", nl=7, ne=800)}

if __name__ == "__main__":
    main(RUNS)
