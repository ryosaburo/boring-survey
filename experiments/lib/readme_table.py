"""compare.py の出力（compare_spatial.json・compare_ward.json）から、README に貼る表を作る。

使い方: uv run python experiments/lib/readme_table.py experiments/E16_gsj_variants/results/compare_spatial.json [--ward ...ward.json]
列: run、MAE 全体（spatial、5 回の平均 ± 標準偏差）、1 km より遠い帯、基準との差（基準 − run、5 回の差の平均 ± 標準偏差、下がった回数）、
    区ごとの交差検証の MAE、80% 区間に入った割合（spatial）。
"""
import argparse
import json

K = "基準との差（基準 − run、正なら run のほうが小さい）"


def table(sp, wd=None):
    d = json.load(open(sp, encoding="utf-8"))
    w = json.load(open(wd, encoding="utf-8")) if wd else None
    out = [f"基準: `{d['基準']}`（spatial 5 回・各回の答え合わせ {d['答え合わせの数（回の平均）']['全体']:.0f} 地点）", "",
           "| run | MAE 全体 | 1 km より遠い | 基準との差 | 区 | 80% 区間 |", "|---|---|---|---|---|---|"]
    for r, m in d["MAE"].items():
        df = d[K].get(r)
        dd = f"{df['全体']['平均']:+.3f} ± {df['全体']['標準偏差']:.3f}（{df['全体']['下がった回数']}）" if df and r != d["基準"] else "—"
        ww = f"{w['MAE'][r]['全体']['平均']:.2f}" if w and r in w["MAE"] else ""
        out.append(f"| {r} | {m['全体']['平均']:.3f} ± {m['全体']['標準偏差']:.3f} | {m['1 km より遠い']['平均']:.2f} | {dd} | {ww} | {d['80% 区間に入った割合（全体）'][r]} |")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spatial")
    ap.add_argument("--ward")
    a = ap.parse_args()
    print(table(a.spatial, a.ward))
