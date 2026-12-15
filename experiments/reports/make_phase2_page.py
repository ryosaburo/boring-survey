"""第 2 期（2026-12-15 の午前）の実験のまとめのページを作る。

使い方: uv run python experiments/reports/make_phase2_page.py
入力:   data/exp/<run>/preds.csv（下の RUNS のうち、あるもの）、experiments/E12_error_analysis/results/analysis*.json、
        experiments/E32_gsj_same_project/results/count.json、experiments/lib/holdout_summary.json、
        experiments/E21_wide_kunijiban/sites_wide_summary_*.json、experiments/E14_support_def/results/compare_both_*.json
出力:   experiments/reports/phase2_page.html、experiments/reports/phase2_numbers.json（ページの数字すべて）
数え方:
  MAE        dev の交差検証（spatial：1 km のブロックと工事で分けた 5 組、乱数を変えて 5 回）で、福岡市内・支持層に届いた・
             標高のずれなしの地点の |推定 − 本当の深さ| の平均。回ごとに出して 5 回の平均（lib/compare.py と同じ）。
  差         基準の MAE − run の MAE を回ごとに出した 5 つの、平均と標準偏差と、下がった回数。正なら run のほうが小さい。
  区         区ごとの交差検証（区をまるごと抜く 1 回）の MAE。
  採用の決まり  基準との差の平均が 5 つの差の標準偏差を超え、5 回中 4 回以上で下がり、区の MAE が上がった分が spatial で下がった分を超えない。
"""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lib"))
from compare import compare  # noqa: E402
from common import PRED_DIR  # noqa: E402

OUT = ROOT / "experiments" / "reports"
E11, E16, XP0 = "E11/best", "E16/both", "E32/best_xp"
BEST = "E30/avg3"  # いまのいちばん（仮の採用）。下の VERDICT と合わせて直す
G_NB, G_EXT, G_ROWS, G_LEARN, G_AVG, G_CHK = ("近くの孔の特徴", "外のデータ（産総研・地理院）", "学習に使う地点", "学び方", "モデルの平均", "リークの確かめ")
RUNS = [  # (run, 群, 変えたこと, 比べる基準)
    ("E16/both", G_EXT, "産総研の孔ごとの層の深さ（近い 8 孔の重み付き平均）を足す", E11),
    ("E16/dem", G_EXT, "産総研の層の深さを 5 m 標高から作る", E11),
    ("E16/hdep", G_EXT, "産総研の層の特徴を孔ごとの深さに置き換える", E11),
    ("E23/k4", G_EXT, "孔ごとの深さを近い 4 孔で作る", E16),
    ("E23/k16", G_EXT, "孔ごとの深さを近い 16 孔で作る", E16),
    ("E23/p1", G_EXT, "孔ごとの深さの重みを距離の 1 乗の逆数に", E16),
    ("E23/k4k16", G_EXT, "孔ごとの深さを 4 孔と 16 孔の両方で", E16),
    ("E19/swale", G_EXT, "明治期の低湿地（地理院タイル）を足す", E11),
    ("E13/elevadj", G_NB, "近い孔の支持層の標高を引き継いだ深さ", E11),
    ("E13/dir", G_NB, "近い 3 孔への向き", E11),
    ("E13/samelf", G_NB, "同じ地形の分類でいちばん近い孔の深さ", E11),
    ("E13/nthr", G_NB, "近い孔の N 値 30・20 の深さ", E11),
    ("E13/cens", G_NB, "支持層に届かなかった近い孔の掘った深さ", E11),
    ("E13/all5", G_NB, "上の 5 つを全部", E11),
    ("E13/soft", G_NB, "近い孔の支持層の下に柔らかい層があるか", E11),
    ("E13/c3", G_NB, "近い孔の「N 値 50 が 3 m 続く」深さ", E11),
    ("E25/rot", G_NB, "座標を 15 度ごとに回した軸 10 本", E16),
    ("E27/k3", G_NB, "近い孔を 3 本並べる（今は 5 本）", E16),
    ("E27/k8", G_NB, "近い孔を 8 本並べる", E16),
    ("E28/idw16", G_NB, "近い 16 孔の重み付き平均からのずれを学ぶ", E16),
    ("E28/zmean5", G_NB, "近い 5 孔の平均からのずれを学ぶ", E16),
    ("E17/flag_train", G_ROWS, "標高のずれで外した 203 地点を学習にだけ戻す", E11),
    ("E18/lb", G_ROWS, "支持層に届かなかった地点を、掘った深さを目的の値にして足す", E11),
    ("E18/lb_w", G_ROWS, "同じ（重み 0.5）", E11),
    ("E21/wide_a", G_ROWS, "福岡市のまわりの広い範囲の地点を学習にだけ足す（取得の途中 1）", E16),
    ("E21/wide_b", G_ROWS, "同じ（取得の途中 2）", E16),
    ("E24/drop", G_ROWS, "支持層の下に柔らかい層がある孔を学習から外す", E16),
    ("E26/sqrt", G_ROWS, "孔の多い工事の孔を軽くする（1/√孔の数）", E16),
    ("E26/inv", G_ROWS, "孔の多い工事の孔を軽くする（1/孔の数）", E16),
    ("E15/log", G_LEARN, "深さの log を学ぶ", E11),
    ("E15/sqrt", G_LEARN, "深さの平方根を学ぶ", E11),
    ("E15/wide", G_LEARN, "パラメータの探す範囲を 12 通りから 24 通りに", E11),
    ("E15/bag5", G_LEARN, "乱数を変えた 5 つのモデルの平均", E11),
    ("E29/wide", G_LEARN, "探す範囲を 24 通りに（産総研の孔ごとの深さあり）", E16),
    ("E29/bag5", G_LEARN, "乱数を変えた 5 つの平均（産総研の孔ごとの深さあり）", E16),
    ("E20/rf", G_AVG, "ランダムフォレストの推定と合わせる", E11),
    ("E20/krig", G_AVG, "クリギングの推定と合わせる", E11),
    ("E20/rf_krig", G_AVG, "ランダムフォレストとクリギングの両方と合わせる", E11),
    ("E22/both_flag", G_AVG, "産総研の孔ごとの深さ＋外した地点を戻す", E16),
    ("E22/both_cens", G_AVG, "産総研の孔ごとの深さ＋届かなかった近い孔", E16),
    ("E22/both_flag_cens", G_AVG, "産総研の孔ごとの深さ＋上の 2 つ", E16),
    ("E30/avg2", G_AVG, "今の地点だけのモデルと、外した地点も足したモデルの平均", E16),
    ("E30/avg3d", G_AVG, "上の 2 つ＋柔らかい層の孔を外したモデルの平均", E16),
    ("E30/avg3", G_AVG, "上の 2 つ＋広い範囲の地点を足したモデルの平均", E16),
    ("E30/avg4", G_AVG, "上の 4 つのモデルの平均", E16),
    ("E31/pbag5", G_AVG, "工事を 80% ずつ抜き出した 5 つのモデルの平均", E16),
    ("E31/pbag10_6", G_AVG, "工事を 60% ずつ抜き出した 10 のモデルの平均", E16),
    ("E32/best_xp", G_CHK, "第 1 期の特徴（同じ工事の産総研の孔を除く）", E11),
    ("E32/both_xp", G_CHK, "産総研の孔ごとの深さを足す（同じ工事の産総研の孔を除く）", XP0),
    ("E30/avg2_xp", G_CHK, "学習の地点を変えた 2 つのモデルの平均（同じ工事の産総研の孔を除く）", XP0),
    ("E30/avg3_xp", G_CHK, "広い範囲の地点を足したモデルも入れた 3 つの平均（同じ工事の産総研の孔を除く）", XP0),
]
VERDICT = {"E16/both": "見直し", "E30/avg2": "仮に採用", "E30/avg3_xp": "採用", "E30/avg2_xp": "決まりを満たす"}  # 決まりの判定に加えて、人が決めたもの
HONEST = "E30/avg3_xp"  # 同じ工事の産総研の孔を除いた条件のいまのいちばん
FIG2 = ("E32/best_xp", HONEST)  # 深さの帯の図で並べる 2 つ（同じ工事の産総研の孔を除いた条件）


def rnd(x, n=3):
    return None if x is None else round(float(x), n)


def main():
    have = [r for r in RUNS if (PRED_DIR / r[0] / "preds.csv").exists()]
    runs = [r[0] for r in have]
    sp, wd = compare("spatial", E11, runs), compare("ward", E11, runs)
    bases = sorted({r[3] for r in have})
    own = {b: (compare("spatial", b, [r[0] for r in have if r[3] == b]), compare("ward", b, [r[0] for r in have if r[3] == b])) for b in bases}
    K = "基準との差（基準 − run、正なら run のほうが小さい）"
    rows = []
    for run, grp, what, base in have:
        s0, w0 = own[base]
        d = s0[K][run]["全体"] if run != base else {"平均": 0.0, "標準偏差": 0.0, "下がった回数": "0/5"}
        de = sp[K][run]["全体"] if run != E11 else {"平均": 0.0, "標準偏差": 0.0, "下がった回数": "0/5"}
        wb, wr = w0["MAE"][base]["全体"]["平均"], w0["MAE"][run]["全体"]["平均"]
        n_down = int(d["下がった回数"].split("/")[0])
        ok = run != base and d["平均"] > d["標準偏差"] and n_down >= 4 and (wb - wr) >= -d["平均"]
        v = VERDICT.get(run) or ("確かめ" if grp == G_CHK else ("決まりを満たす" if ok else ("上がった" if d["平均"] < 0 and n_down <= 1 else "決まりを満たさない")))
        rows.append({"run": run, "群": grp, "変えたこと": what, "基準": base, "MAE": rnd(sp["MAE"][run]["全体"]["平均"]),
                     "MAE_sd": rnd(sp["MAE"][run]["全体"]["標準偏差"]), "遠い帯": rnd(sp["MAE"][run]["1 km より遠い"]["平均"], 2),
                     "区": rnd(wd["MAE"][run]["全体"]["平均"], 2), "区間": sp["80% 区間に入った割合（全体）"][run],
                     "差_基準": rnd(d["平均"]), "差_基準_sd": rnd(d["標準偏差"]), "下がった回数": d["下がった回数"],
                     "区_基準": rnd(wb, 2), "差_E11": rnd(de["平均"]), "差_E11_sd": rnd(de["標準偏差"]), "下がった回数_E11": de["下がった回数"],
                     "決まり": ok, "判定": v})
    ref = {"MAE": rnd(sp["MAE"][E11]["全体"]["平均"]), "区": rnd(wd["MAE"][E11]["全体"]["平均"], 2), "区間": sp["80% 区間に入った割合（全体）"][E11],
           "遠い帯": rnd(sp["MAE"][E11]["1 km より遠い"]["平均"], 2), "答え合わせの地点（回の平均）": sp["答え合わせの数（回の平均）"]["全体"]}
    best = next(r for r in rows if r["run"] == BEST)
    hx = {r["run"]: r for r in rows if r["基準"] == XP0}
    honest = {"基準": next((r for r in rows if r["run"] == XP0), None), "run": hx}
    e16 = next(r for r in rows if r["run"] == E16)
    # 深さの帯ごとの誤差（E12 の分け方）
    an = {}
    for run, f in [(E11, "analysis.json")] + [(x, "analysis_" + x.replace("/", "_") + ".json") for x in (E16, BEST) + FIG2]:
        p = ROOT / "experiments" / "E12_error_analysis" / "results" / f
        if p.exists():
            a = json.loads(p.read_text(encoding="utf-8"))
            an[run] = {"深さ": a["本当の深さの帯"], "柔らかい層": a["支持層の下に柔らかい層（N 値 30 未満）がある"],
                       "近い孔どうし": a["近い孔どうしの深さの差"]}
    cnt = json.loads((ROOT / "experiments" / "E32_gsj_same_project" / "results" / "count.json").read_text(encoding="utf-8"))
    hold = json.loads((ROOT / "experiments" / "lib" / "holdout_summary.json").read_text(encoding="utf-8"))
    wide = {}
    for t in ("a", "b"):
        p = ROOT / "experiments" / "E21_wide_kunijiban" / f"sites_wide_summary_{t}.json"
        if p.exists():
            w = json.loads(p.read_text(encoding="utf-8"))
            wide[t] = {k: w[k] for k in ("XML の地点", "学習に使える地点（use=1）", "うち標高のずれ")}
            rj = ROOT / "experiments" / "E21_wide_kunijiban" / "results" / f"wide_{t}" / "run.json"
            if rj.exists():
                wide[t]["学習に足した地点"] = json.loads(rj.read_text(encoding="utf-8")).get("設定", {}).get("広い範囲の地点")
    e14 = {}
    for s in ("spatial", "ward"):
        p = ROOT / "experiments" / "E14_support_def" / "results" / f"compare_both_{s}.json"
        if p.exists():
            c = json.loads(p.read_text(encoding="utf-8"))
            e14[s] = {r: c["MAE"][r]["全体"]["平均"] for r in c["MAE"]}
            if s == "spatial":
                e14["差"] = c[K]["E14/both"]["全体"]
                e14["区間"] = c["80% 区間に入った割合（全体）"]
    leak = json.loads((ROOT / "experiments" / "E16_gsj_variants" / "results" / "both" / "results.json").read_text(encoding="utf-8"))["リークの数（全回・全組の合計）"]
    nums = {"定義": __doc__.strip(), "リーク（E16/both）": leak, "基準 E11/best": ref, "いちばん": best, "E16/both": e16, "run": rows, "深さの帯": an,
            "産総研の同じ工事の孔": {k: v for k, v in cnt.items() if k != "定義"}, "テスト用の地点": hold, "広い範囲": wide, "支持層の別の定義": e14,
            "試した run の数": len(rows), "図2": [x for x in FIG2 if x in an], "同じ工事の孔を除いた数え": honest}
    (OUT / "phase2_numbers.json").write_text(json.dumps(nums, ensure_ascii=False, indent=1), encoding="utf-8")
    page = TEMPLATE.replace("__DATA__", json.dumps(nums, ensure_ascii=False).replace("</", "<\\/"))
    for k, v in fills(nums).items():
        page = page.replace("{{" + k + "}}", html.escape(str(v)))
    assert "{{" not in page, page[page.index("{{"):page.index("{{") + 40]
    (OUT / "phase2_page.html").write_text(page, encoding="utf-8")
    print("run", len(rows), "いちばん", best["MAE"], "E16/both", e16["MAE"], "基準", ref["MAE"])


def fills(n):
    b, e, r = n["いちばん"], n["E16/both"], n["基準 E11/best"]
    c, h = n["産総研の同じ工事の孔"], n["テスト用の地点"]
    chk = {x["run"]: x for x in n["run"] if x["群"] == G_CHK}
    xp = chk.get("E32/both_xp")
    e14 = n["支持層の別の定義"]
    w = n["広い範囲"].get("b") or n["広い範囲"].get("a") or {}
    wr = {x["run"]: x for x in n["run"]}.get("E21/wide_b") or {x["run"]: x for x in n["run"]}.get("E21/wide_a")
    lk = n["リーク（E16/both）"].get("spatial", n["リーク（E16/both）"])
    hz = n["同じ工事の孔を除いた数え"]
    h0, ha, hb = hz["基準"], hz["run"].get(HONEST), hz["run"].get("E32/both_xp")
    ex = {"h_ref": f"{h0['MAE']:.2f}" if h0 else "", "h_ref_ward": f"{h0['区']:.2f}" if h0 else "", "h_ref_cov": f"{h0['区間']:.3f}" if h0 else "",
          "h_best": f"{ha['MAE']:.2f}" if ha else "（回している）", "h_d": f"{ha['差_基準']:.3f}" if ha else "", "h_sd": f"{ha['差_基準_sd']:.3f}" if ha else "",
          "h_down": ha["下がった回数"] if ha else "", "h_ward": f"{ha['区']:.2f}" if ha else "", "h_cov": f"{ha['区間']:.3f}" if ha else "",
          "h_far": f"{ha['遠い帯']:.2f}" if ha else "", "h_ref_far": f"{h0['遠い帯']:.2f}" if h0 else "",
          "xpx_mae": f"{hb['MAE']:.2f}" if hb else "", "xpx_d": f"{hb['差_基準']:.3f}" if hb else "", "xpx_sd": f"{hb['差_基準_sd']:.3f}" if hb else "",
          "xpx_down": hb["下がった回数"] if hb else "", "xpx_w": f"{hb['区']:.2f}" if hb else ""}
    R_ = {x["run"]: x for x in n["run"]}
    a2, a3, h2 = R_.get("E30/avg2"), R_.get("E30/avg3"), R_.get("E30/avg2_xp")
    ex.update({"a2_d": f"{a2['差_基準']:.3f}", "a2_sd": f"{a2['差_基準_sd']:.3f}", "a2_ward": f"{a2['区']:.2f}", "a2_cov": f"{a2['区間']:.3f}",
               "a3_d": f"{a3['差_基準']:.3f}", "a3_sd": f"{a3['差_基準_sd']:.3f}", "a3_down": a3["下がった回数"], "a3_ward": f"{a3['区']:.2f}",
               "h2_best": f"{h2['MAE']:.2f}", "h2_ward": f"{h2['区']:.2f}"})
    return {**ex, "leak_n": lk.get("n_test", ""), "leak_proj": lk.get("same_project", ""), "leak_50": lk.get("within_50m", ""),
            "n_runs": n["試した run の数"], "ref_mae": f"{r['MAE']:.2f}", "best_mae": f"{b['MAE']:.2f}", "best_d": f"{b['差_E11']:.2f}",
            "best_d_sd": f"{b['差_E11_sd']:.2f}", "best_down": b["下がった回数_E11"], "best_cov": f"{b['区間']:.3f}", "ref_cov": f"{r['区間']:.3f}",
            "best_ward": f"{b['区']:.2f}", "ref_ward": f"{r['区']:.2f}", "best_far": f"{b['遠い帯']:.2f}", "ref_far": f"{r['遠い帯']:.2f}",
            "e16_mae": f"{e['MAE']:.2f}", "e16_d": f"{e['差_E11']:.3f}", "e16_sd": f"{e['差_E11_sd']:.3f}", "e16_ward": f"{e['区']:.2f}",
            "avg_d": f"{b['差_基準']:.3f}", "avg_sd": f"{b['差_基準_sd']:.3f}", "avg_ward_base": f"{b['区_基準']:.2f}",
            "n_eval": f"{r['答え合わせの地点（回の平均）']:.0f}",
            "gsj_holes": c["産総研の孔"], "gsj_linked": c["私たちの地点と結べた孔"], "gsj_share": f"{c['その割合'] * 100:.1f}",
            "gsj_n": c["近い 8 孔に同じ工事の孔が 1 本でもある地点"], "gsj_frac": f"{c['近い 8 孔の中の同じ工事の孔の割合（平均）'] * 100:.1f}",
            "xp_mae": f"{xp['MAE']:.2f}" if xp else "（回している）", "xp_d": f"{xp['MAE'] - e['MAE']:+.3f}" if xp else "",
            "best_xp_d": f"{chk['E32/best_xp']['MAE'] - r['MAE']:+.3f}" if "E32/best_xp" in chk else "",
            "test_n": h["答え合わせできる地点（市内・届いた・標高のずれなし）"]["test"], "dev_n": h["答え合わせできる地点（市内・届いた・標高のずれなし）"]["dev"],
            "e14_best": f"{e14.get('spatial', {}).get('E14/best', float('nan')):.2f}", "e14_both": f"{e14.get('spatial', {}).get('E14/both', float('nan')):.2f}",
            "e14_ward_best": f"{e14.get('ward', {}).get('E14/best', float('nan')):.2f}", "e14_ward_both": f"{e14.get('ward', {}).get('E14/both', float('nan')):.2f}",
            "wide_xml": w.get("XML の地点", ""), "wide_use": w.get("学習に使える地点（use=1）", ""), "wide_added": w.get("学習に足した地点", ""),
            "wide_mae": f"{wr['MAE']:.2f}" if wr else "", "wide_d": f"{wr['差_基準']:+.3f}" if wr else "", "wide_sd": f"{wr['差_基準_sd']:.3f}" if wr else "",
            "wide_ward": f"{wr['区']:.2f}" if wr else "", "wide_run": wr["run"] if wr else ""}


TEMPLATE = (OUT / "phase2_template.html").read_text(encoding="utf-8") if (OUT / "phase2_template.html").exists() else ""

if __name__ == "__main__":
    main()
