"""実験の run.py から使う：--only で run を選んで回す。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(runs):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="回す run の名前（カンマ区切り）。空ならすべて")
    a = ap.parse_args()
    names = a.only.split(",") if a.only else list(runs)
    for n in names:
        runs[n]()
