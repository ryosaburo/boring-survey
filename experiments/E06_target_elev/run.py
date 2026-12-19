"""E06：支持層の「深さ」ではなく「標高」（孔口標高 − 深さ）を学び、深さに戻す。

問い: 支持層の面は、地表の起伏に沿う深さよりも、標高のほうがなめらかにつながるのではないか
      （埋め立て地や谷では、地表の高さが違っても支持層の標高がそろうことがある）。
使い方: uv run python experiments/E06_target_elev/run.py [--only elev_terrain_all]
run:
  elev_terrain_all   E03/terrain_all と同じ特徴で、標高を学ぶ（近くの地点の特徴も標高で作る）
  elev_gsj20_all     E05/gsj20_all と同じ特徴で、標高を学ぶ
  elev_kriging_all   クリギングで標高を補間し、深さに戻す（E01/kriging_all と比べる）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from baselines import Kriging  # noqa: E402
from cli import main  # noqa: E402
from common import D, load  # noqa: E402
from gbm import gbm_model, load_extra  # noqa: E402
from runner import run  # noqa: E402

SPLITS = ("spatial", "ward")
TF, G20 = D / "terrain_features.csv", D / "gsj_features_r20.csv"


def go(name, files):
    rows = load()
    X, cols = load_extra(files, rows)
    run("E06", name, gbm_model(X, cols, target="elev"), SPLITS, "all", {"目的の値": "支持層の標高", "特徴": " + ".join(f.stem for f in files)}, files, rows)


def kriging_elev(c, tr, te):
    y = c.elev - c.z
    m = Kriging().fit(c.xy[tr], y[tr], c.proj[tr])
    p, lo, hi = m.predict(c.xy[te])
    return {"pred": c.elev[te] - p, "lo": c.elev[te] - hi, "hi": c.elev[te] - lo}


RUNS = {"elev_terrain_all": lambda: go("elev_terrain_all", [TF]),
        "elev_gsj20_all": lambda: go("elev_gsj20_all", [TF, G20]),
        "elev_kriging_all": lambda: run("E06", "elev_kriging_all", kriging_elev, SPLITS, "all", {"目的の値": "支持層の標高", "方法": "クリギング"})}

if __name__ == "__main__":
    main(RUNS)
