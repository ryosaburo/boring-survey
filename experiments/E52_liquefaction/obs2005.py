"""2005 年福岡県西方沖地震の液状化（噴砂）地点を、地盤工学会の報告（図−6.1）の赤い丸から読み取り、緯度経度を付ける。
使い方: uv run python experiments/E52_liquefaction/obs2005.py 図のPNG（pdftoppm -r 170 の 32 ページ） → obs2005.json
位置合わせ: 埋立地の角 14 点（図の座標と地理院地図 z14 の座標）の一次変換。残差を obs2005.json に残す。"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
X0, Y0, Z = 14122, 6562, 14   # 地理院地図の左上のタイル
CP = [((510, 1090), (565, 1285)), ((1118, 848), (1172, 1047)), ((1085, 885), (1142, 1085)), ((1190, 765), (1240, 957)),
      ((1140, 812), (1190, 1015)), ((1280, 437), (1310, 607)), ((1180, 715), (1228, 905)), ((1210, 315), (1250, 498)),
      ((1130, 265), (1170, 452)), ((1088, 145), (1120, 335)), ((958, 915), (1012, 1120)), ((1020, 893), (1075, 1092)),
      ((827, 952), (880, 1157)), ((135, 1020), (183, 1258))]


def ll(px, py):
    n = 2 ** Z; x, y = X0 + px / 256, Y0 + py / 256
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))), x / n * 360 - 180


def main():
    im = Image.open(sys.argv[1]).convert("RGB").crop((170, 870, 1270, 1740)).resize((1650, 1305))
    a = np.asarray(im).astype(int)
    red = a[..., 0] - np.maximum(a[..., 1], a[..., 2]) > 90
    red[960:1050, 1330:] = False   # 凡例
    L, n = ndimage.label(red)
    A = np.array([[x, y, 1] for (x, y), _ in CP], float); B = np.array([q for _, q in CP], float)
    M, *_ = np.linalg.lstsq(A, B, rcond=None)
    mpp = 156543.03 * math.cos(math.radians(33.6)) / 2 ** Z
    res = np.hypot(*(A @ M - B).T) * mpp
    areas = [(L == i).sum() for i in range(1, n + 1)]
    one = np.median([v for v in areas if v > 25])
    P = []
    for i in range(1, n + 1):
        if areas[i - 1] < 25: continue
        ys, xs = np.where(L == i); k = max(1, int(round(areas[i - 1] / one)))
        # つながった丸は k 個に分ける（k-means）
        pts = np.c_[xs, ys].astype(float); rng = np.random.default_rng(0); c = pts[rng.choice(len(pts), k, replace=False)]
        for _ in range(30):
            g = ((pts[:, None] - c[None]) ** 2).sum(-1).argmin(1); c = np.array([pts[g == j].mean(0) if (g == j).any() else c[j] for j in range(k)])
        for x, y in c:
            la, lo = ll(*(np.array([x, y, 1]) @ M)); P.append([round(la, 5), round(lo, 5)])
    out = {"定義": __doc__, "地点の数": len(P), "位置合わせの残差_m": {"中央": round(float(np.median(res))), "最大": round(float(res.max()))}, "点": P}
    (Path(__file__).parent / "obs2005.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(P), out["位置合わせの残差_m"], M.round(3).tolist())
    g = Image.open(Path(sys.argv[1]).parent / "gsi_grid.png"); from PIL import ImageDraw
    d = ImageDraw.Draw(g)
    for la, lo in P:
        t = 2 ** Z; x = ((lo + 180) / 360 * t - X0) * 256; y = ((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * t - Y0) * 256
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(230, 0, 0), outline="white")
    g.crop((100, 150, 1500, 1450)).save(Path(sys.argv[1]).parent / "obs_on_map.png")


if __name__ == "__main__":
    main()
