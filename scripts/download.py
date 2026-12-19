"""Step 0: 福岡市ボーリング調査データのPDFを一括ダウンロードし、メタデータをCSVに残す。

使い方: python3 scripts/download.py
出力:   data/raw/*.pdf, data/metadata.csv
標準ライブラリのみで動く。すでにあるファイル（サイズ一致）はスキップする。
"""
import csv
import json
import time
import urllib.request
from pathlib import Path

API = "https://data.bodik.jp/api/3/action/package_show?id=401307_boring_survey"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
META = ROOT / "data" / "metadata.csv"
UA = {"User-Agent": "boring-survey-downloader"}


def fetch(url, timeout=120):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    resources = json.loads(fetch(API))["result"]["resources"]
    rows, failed = [], []
    for i, res in enumerate(resources, 1):
        url = res["url"]
        # 元のファイル名は重複する（no.1.pdf など）ので、resource_id を頭に付ける
        filename = f'{res["id"]}_{url.rsplit("/", 1)[-1]}'
        dest = RAW / filename
        size = int(res["size"]) if res.get("size") else None
        name = res["name"]
        rows.append({
            "filename": filename,
            "name": name,
            "year": name.split()[0],
            "size": size,
            "url": url,
            "resource_id": res["id"],
        })
        if dest.exists() and (size is None or dest.stat().st_size == size):
            continue
        for attempt in range(3):
            try:
                data = fetch(url)
                if size is not None and len(data) != size:
                    raise IOError(f"size mismatch {len(data)} != {size}")
                dest.write_bytes(data)
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 2:
                    failed.append((filename, str(e)))
                time.sleep(2)
        print(f"[{i}/{len(resources)}] {filename}", flush=True)
        time.sleep(0.3)  # サーバーに負荷をかけない

    with META.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"done: {len(rows) - len(failed)}/{len(rows)} files, metadata -> {META}")
    for fn, err in failed:
        print(f"FAILED {fn}: {err}")


if __name__ == "__main__":
    main()
