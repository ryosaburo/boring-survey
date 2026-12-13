"""読み取った柱状図（data/derived/claude_extract/*.json）が、それ自体の中で辻褄が合うかを数える。

使い方: python3 scripts/check_consistency.py
出力:   data/derived/consistency_check.csv（1 行 = 1 ファイル × 検査）と、標準出力の系統別の要約

C 系統は文字層がなく正解と比べられないので、この検査だけが手がかりになる（A・B も同じ検査をかける）。
辻褄が合っても正しいとは限らない（同じ読み違いが両方に入れば通る）。正解との一致ではなく、上限の目安。

検査（1 件ずつ数える）:
  layer_contiguous  層 i の下端 = 層 i+1 の上端（0.01 m まで）。層の数 − 1 件
  layer_first_zero  最初の層の上端が 0
  layer_to_total    最後の層の下端 = 総掘進長（0.01 m まで。総掘進長が null なら数えない）
  spt_sum           10cm ごとの打撃回数が 3 つそろい、合計が 50 未満のとき、合計 = N 値
  spt_increasing    試験の深度が前の試験より深い。試験の数 − 1 件
"""
import collections
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "data" / "derived" / "claude_extract"
CLS = ROOT / "data" / "derived" / "city_classify.csv"
OUT = ROOT / "data" / "derived" / "consistency_check.csv"


def checks(d):
    out = collections.defaultdict(lambda: [0, 0, []])  # 件数, 合った数, 合わなかった値

    def add(key, ok, what):
        out[key][0] += 1
        out[key][1] += bool(ok)
        if not ok:
            out[key][2].append(what)

    L = [x for x in d.get("layers") or [] if x.get("top_m") is not None and x.get("bottom_m") is not None]
    if L:
        add("layer_first_zero", abs(L[0]["top_m"]) < 0.005, f'{L[0]["top_m"]}')
        for a, b in zip(L, L[1:]):
            add("layer_contiguous", abs(a["bottom_m"] - b["top_m"]) < 0.015, f'{a["bottom_m"]}/{b["top_m"]}')
        if d.get("total_depth_m") is not None:
            add("layer_to_total", abs(L[-1]["bottom_m"] - d["total_depth_m"]) < 0.015, f'{L[-1]["bottom_m"]}/{d["total_depth_m"]}')
    S = [s for s in d.get("spt") or [] if s.get("depth_m") is not None]
    for s in S:
        b = s.get("blows_10cm") or []
        if len(b) == 3 and all(isinstance(x, (int, float)) for x in b) and sum(b) < 50 and s.get("n_value") is not None:
            add("spt_sum", sum(b) == s["n_value"], f'{s["depth_m"]}:{b}={s["n_value"]}')
    for a, b in zip(S, S[1:]):
        add("spt_increasing", b["depth_m"] > a["depth_m"], f'{a["depth_m"]}->{b["depth_m"]}')
    return out


def main():
    cls = {r["filename"][:8]: r["class"] for r in csv.DictReader(CLS.open(encoding="utf-8"))}
    rows = []
    for f in sorted(EX.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for key, (n, ok, bad) in checks(d).items():
            rows.append({"file": f.stem, "class": cls[f.stem], "check": key, "n": n, "ok": ok, "bad": " ".join(bad)})
    with OUT.open("w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=["file", "class", "check", "n", "ok", "bad"])
        w.writeheader()
        w.writerows(rows)
    tot = collections.defaultdict(lambda: [0, 0])
    nfile = collections.defaultdict(set)
    for r in rows:
        tot[(r["class"], r["check"])][0] += r["n"]
        tot[(r["class"], r["check"])][1] += r["ok"]
        nfile[r["class"]].add(r["file"])
    for c in sorted(nfile):
        print(f"{c} 系統 {len(nfile[c])} 件")
        for (cc, k), (n, ok) in sorted(tot.items()):
            if cc == c:
                print(f"  {k}: {ok}/{n}")
    for r in rows:
        if r["bad"]:
            print(" 合わない", r["class"], r["file"], r["check"], r["bad"])


if __name__ == "__main__":
    main()
