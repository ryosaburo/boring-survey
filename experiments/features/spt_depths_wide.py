"""広い範囲の KuniJiban の地点（data/derived/sites_wide.csv の地点）について、spt_depths.py と同じ列を作る（E38）。

使い方: uv run python experiments/features/spt_depths_wide.py
入力:   data/derived/sites_wide.csv（地点の一覧。今の表の地点だけを作り、表は変えない）、data/kunijiban_wide/xml/boring/<番号>.xml
        （<標準貫入試験_開始深度> と <標準貫入試験_合計打撃回数>。build_wide.py と同じ読み方）
出力:   data/derived/spt_depths_wide.csv（列は spt_depths.csv と同じ。定義は spt_depths.py の row）
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dataset as bd  # noqa: E402
from spt_depths import row  # noqa: E402

D = ROOT / "data" / "derived"
X = ROOT / "data" / "kunijiban_wide" / "xml" / "boring"


def main():
    out, miss = [], 0
    for r in csv.DictReader((D / "sites_wide.csv").open(encoding="utf-8")):
        f = X / (r["site"].removeprefix("kuniw_") + ".xml")
        if not f.exists():
            miss += 1
            continue
        t = open(f, "rb").read().decode("cp932", errors="replace")
        spt = [(bd.fnum(bd.g(b, "標準貫入試験_開始深度")), bd.fnum(bd.g(b, "標準貫入試験_合計打撃回数")))
               for b in re.findall(r"<標準貫入試験>(.*?)</標準貫入試験>", t, re.S)]
        out.append(row(r["site"], spt))
    with (D / "spt_depths_wide.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print("地点", len(out), "XML が無い", miss)


if __name__ == "__main__":
    main()
