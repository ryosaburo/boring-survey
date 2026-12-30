"""features_68.csv を 1 枚の表（features_68.xlsx）にする。使い方: uv run --with openpyxl python experiments/reports/slides_fig/feature_xlsx.py"""
import csv, re
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
H = Path(__file__).parent
R = list(csv.DictReader((H / "features_68.csv").open(encoding="utf-8-sig")))
SRC = {"近くのボーリング": "福岡市オープンデータ、国土地盤情報（KuniJiban）", "地形": "国土地理院 地理院タイル", "地層": "産総研 海陸シームレス地質情報集 S-3（2013）"}
FILL = {"近くのボーリング": "DCEBE8", "地形": "E3E9F2", "地層": "FBE9DD"}
wb = Workbook(); w = wb.active; w.title = "特徴量"
w.append(["番号", "まとまり", "意味", "深度との順位相関", "重要度（%）", "列名", "元のデータ"])
for r in R:
    c = r["深度との順位相関"]
    w.append([int(r["番号"]), r["まとまり"], r["意味"], float(c) + 0.0 if c else "計算できない", float(r["重要度（%）"]), r["列名"], SRC[r["まとまり"]]])
for c in w[1]: c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="D9DDE3"); c.alignment = Alignment(wrap_text=True, vertical="center")
for row in w.iter_rows(min_row=2):
    row[1].fill = PatternFill("solid", fgColor=FILL[row[1].value])
    row[2].alignment = row[6].alignment = Alignment(wrap_text=True, vertical="top")
    row[3].number_format = "+0.00;-0.00;0.00"; row[4].number_format = "0.00"; row[3].alignment = Alignment(horizontal="right")
for k, v in zip("ABCDEFG", (7, 18, 52, 13, 12, 26, 44)): w.column_dimensions[k].width = v
w.freeze_panes = "A2"
n = wb.create_sheet("読み方")
for t in [["項目", "説明"], ["予測する値", "支持層の深度（m）。N 値 50 以上が始まり、その下 3 m も 50 以上が続く最初の深度"],
          ["深度との順位相関", "スピアマンの順位相関。学習データの福岡市内 590 地点。＋は値が増えるほど支持層が深く、−は浅い。「計算できない」は、590 地点に該当する地点が無い項目"],
          ["重要度（%）", "LightGBM の木の分岐で減った誤差の割合（gain）。工事と 1 km 四方で分けた交差検証 5 回の合計。68 項目の合計が 100"],
          ["近くのボーリングの作り方", "支持層まで掘った学習データの地点だけを使う。同じ工事の地点は除く"],
          ["地層の「地表を基準」", "産総研のボーリングごとに地表から層の底までを出し、近い 8 本を距離で重み付けして平均した値"],
          ["地層の「標高を基準」", "層の底の標高を近い 8 本で重み付けして平均し、その地点の標高から引いた値"],
          ["並び順", "まとまりごとに、重要度の高い順"]]: n.append(t)
for c in n[1]: c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="D9DDE3")
for row in n.iter_rows(min_row=2): row[1].alignment = Alignment(wrap_text=True, vertical="top"); row[0].alignment = Alignment(vertical="top", wrap_text=True)
n.column_dimensions["A"].width = 26; n.column_dimensions["B"].width = 80
wb.save(H / "features_68.xlsx"); print(w.max_row, sum(float(r["重要度（%）"]) for r in R))
