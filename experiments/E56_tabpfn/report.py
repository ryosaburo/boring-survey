"""TabPFN（E56）・深さごとの確率（E57・E58）・その平均を、LightGBM 1 つ（E55/base）と同じ組・同じ地点で比べる → results/compare.json"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib")); import blend  # noqa: E402
o = {"定義": __doc__}; M = [("p2+tab", ["p2", "tab"]), ("avg3+tab", ["avg3", "tab"]), ("haz_c+tab", ["haz_c", "tab"])]
for k, b, t, sd in (("いつもの組分け 0〜4", "E55/base/preds.csv", "", range(5)), ("新しい組分け 5〜12", "E55/confirm/base", "", range(5, 13)), ("区", "E55/confirm/base_ward", "_ward", [0])):
    print(k); o[k] = blend.table({"base": b, "haz_c": "E57/haz_c" + t, "p2": "E58/p2" + t, "avg3": "E58/avg3" + t, "tab": "E56/depth" + t, **({"tablog": "E56/log"} if sd == range(5) else {})}, M, sd)
(Path(__file__).parent / "results/compare.json").write_text(json.dumps(o, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
