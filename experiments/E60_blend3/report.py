"""E59・E60 の版と、混ぜ方の比べ（いつもの組分け 0〜4、base は E55/base）→ results/compare.json。混ぜる重みは同じにそろえ、結果では選ばない。"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib")); import blend  # noqa: E402
S = {"base": "E55/base/preds.csv", "tab": "E56/depth", "p2": "E58/p2", "f": "E59/f", "g": "E59/g", "fg": "E59/fg", "w": "E59/w", "pair": "E60/pair"}
o = {"定義": __doc__, "結果": blend.table(S, [("p2+tab", ["p2", "tab"]), ("p2+f", ["p2", "f"]), ("p2+tab+pair", ["p2", "tab", "pair"]), ("p2+tab+f+w", ["p2", "tab", "f", "w"])], range(5))}
E = Path(__file__).parent / "results"; E.mkdir(exist_ok=True); (E / "compare.json").write_text(json.dumps(o, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
