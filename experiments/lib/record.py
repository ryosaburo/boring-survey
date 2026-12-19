"""実験の記録：走らせた条件（コマンド・コミット・版・入力のハッシュ）を run.json に残す。

1 回の実行（run）ごとに experiments/<実験>/results/<run>/ に
  run.json      … 実験の番号、run の名前、コマンド、始めと終わりの時刻、かかった秒、git のコミットと未コミットの変更の有無、
                  Python とライブラリの版、入力ファイルの sha256（先頭 12 桁）、設定
  results.json  … 成績（common.summarize を 5 回でまとめたもの）とリークの数など
を書き、地点ごとの推定は data/exp/<実験>/<run>/preds.csv に書く（大きいのでコミットしない）。
"""
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from common import EXP, PRED_DIR, ROOT


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def git(*a):
    try:
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


def versions():
    out = {"python": platform.python_version()}
    for m in ("numpy", "scipy", "lightgbm", "sklearn", "shapely", "pandas"):
        mod = sys.modules.get(m)
        if mod is not None:
            out[m] = getattr(mod, "__version__", "")
    return out


class Run:
    def __init__(self, exp_id, name, config, inputs):
        self.exp_id, self.name, self.config = exp_id, name, config
        dirs = [p for p in EXP.iterdir() if p.is_dir() and p.name.startswith(exp_id + "_")]
        assert len(dirs) == 1, f"experiments/{exp_id}_* が 1 つでない: {dirs}"
        self.dir = dirs[0] / "results" / name
        self.pred_dir = PRED_DIR / exp_id / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.pred_dir.mkdir(parents=True, exist_ok=True)
        self.t0 = time.time()
        self.meta = {"実験": exp_id, "run": name, "コマンド": " ".join(sys.argv), "始め": datetime.now().isoformat(timespec="seconds"),
                     "コミット": git("rev-parse", "--short", "HEAD"), "未コミットの変更": bool(git("status", "--porcelain", "--", "experiments", "scripts")),
                     "設定": config, "入力": {str(Path(p).relative_to(ROOT)): sha(p) for p in inputs}}

    def finish(self, results):
        self.meta["終わり"] = datetime.now().isoformat(timespec="seconds")
        self.meta["かかった秒"] = round(time.time() - self.t0, 1)
        self.meta["版"] = versions()
        (self.dir / "run.json").write_text(json.dumps(self.meta, ensure_ascii=False, indent=1), encoding="utf-8")
        (self.dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"記録: {self.dir.relative_to(ROOT)}（推定は {self.pred_dir.relative_to(ROOT)}）")
