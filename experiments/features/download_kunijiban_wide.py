"""国土地盤情報（KuniJiban）のボーリングを、福岡市のまわりの広い範囲で取る（E21。学習にだけ足すため）。

使い方: uv run python experiments/features/download_kunijiban_wide.py [--search-only]
出力（data/kunijiban_wide/。今のデータ data/kunijiban/ は変えない）:
  search.ndjson        広い四角（BBOX_WIDE）で検索した全件
  new_ids.txt          そのうち data/kunijiban/search.ndjson に無い地点（= 今の四角の外）
  xml/boring/<id>.xml  new_ids のボーリング交換用データ（Shift_JIS のまま）。福岡市の中心に近い順に取る
  missing.txt、SOURCE.txt
取得の間隔・出典・利用規約は scripts/download_kunijiban.py と同じ（KuniJiban へは 1 秒に 1 回）。
"""
import datetime
import json
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import download_kunijiban as dk  # noqa: E402

OUT = ROOT / "data" / "kunijiban_wide"
BBOX_WIDE = (34.05, 129.90, 33.20, 130.90)  # 北, 西, 南, 東。糸島・宗像・古賀・筑紫野・飯塚の西まで


def search():
    path = OUT / "search.ndjson"
    if path.exists():
        return [json.loads(line) for line in path.open(encoding="utf-8")]
    bbox = ",".join(str(v) for v in BBOX_WIDE)
    rows, page, pages = [], 1, 1
    while page <= pages:
        body, _ = dk.fetch(f"{dk.KJ}server/search.php?{urllib.parse.urlencode({'bbox': bbox, 'page': page})}")
        data = json.loads(body)["data"]
        pages = data["meta"]["pages"]
        rows += data["values"]
        print(f"search {page}/{pages}", flush=True)
        page += 1
        time.sleep(dk.KJ_INTERVAL)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return rows


def main():
    (OUT / "xml" / "boring").mkdir(parents=True, exist_ok=True)
    rows = search()
    known = {str(json.loads(line)["id"]) for line in (ROOT / "data" / "kunijiban" / "search.ndjson").open(encoding="utf-8")}
    new = [r for r in rows if str(r["id"]) not in known and (r.get("boring_xml_url") or 0) > 0]
    # 福岡市の中心（33.59, 130.40）に近い順に取る（途中で止めても、近いものから使えるように）
    import math
    def dist(r):
        try:
            return math.hypot((float(r["latitude"]) - 33.59) * 110.95, (float(r["longitude"]) - 130.40) * 92.7)
        except (TypeError, ValueError):
            return 1e9
    new.sort(key=dist)
    (OUT / "new_ids.txt").write_text("\n".join(str(r["id"]) for r in new) + "\n", encoding="utf-8")
    print(f"広い四角 {len(rows)} 件、今の四角の外で XML のある地点 {len(new)} 件", flush=True)
    if "--search-only" in sys.argv:
        return
    missing = []
    dk.OUT = OUT  # get_xml の保存先を広い範囲の置き場にする
    for i, r in enumerate(new, 1):
        dk.get_xml("boring", r["id"], missing)
        if i % 50 == 0:
            print(f"xml {i}/{len(new)}", flush=True)
    (OUT / "missing.txt").write_text("\n".join(missing) + ("\n" if missing else ""), encoding="utf-8")
    (OUT / "SOURCE.txt").write_text(
        "出典: 国土地盤情報検索サイト「KuniJiban」の地盤情報（国土交通省・国立研究開発法人土木研究所・国立研究開発法人港湾空港技術研究所）\n"
        "https://www.kunijiban.pwri.go.jp/\n利用規約: https://www.kunijiban.pwri.go.jp/jp/terms.html\n"
        "注意: 国土地盤情報センターで未検定のデータ。原本との照合はされていない。\n"
        f"検索範囲 BBOX(北,西,南,東): {BBOX_WIDE}（data/kunijiban の四角 {dk.BBOX} にある地点は除く）\n"
        f"取得日: {datetime.date.today().isoformat()}\n", encoding="utf-8")
    print(f"取れなかった XML {len(missing)} 件")


if __name__ == "__main__":
    main()
