"""柱状図の土の名前を、液状化の計算で使う分類に分ける。最後に書かれた語が主な土、「質」「混じり」が副。"""
import re

ROCK = re.compile("岩|頁|石炭|炭質|コンクリート|アスファルト|コア|空洞|片麻")
WEATHERED = re.compile("マサ|まさ|真砂|風化|残積")
CLAY_END = re.compile("(粘土|シルト|粘性土|ローム|腐植土|泥炭|有機質土|泥|ピート|黒ボク)$")


def soil_class(name):
    """rock 岩 / masa 風化花崗岩の土 / fill 埋土・盛土（中身が書かれていない）/ clay 粘性土 / silty_sand / sand_gravelly / sand / gravel / other"""
    s = re.sub(r"[\s　]", "", name or "")
    s = re.sub(r"[（(][^）)]*[）)]", "", s) or s
    if not s: return "other"
    fill = re.match(r"^(埋土|盛土|埋立土|表土|客土|堤体盛土)[・、,/]?", s)
    if fill and len(s) > fill.end(): s = s[fill.end():]
    elif fill: return "fill"
    if WEATHERED.search(s): return "masa"
    if ROCK.search(s): return "rock"
    if "火山灰" in s and "砂" not in s: return "clay"
    if CLAY_END.search(s): return "clay"
    if re.search("(礫|砂利|玉石|砕石|礫質土|栗石)$", s): return "gravel"
    if "砂" in s:
        if re.search("(シルト|粘土|粘性土|細粒分|火山灰|凝灰)", s): return "silty_sand"
        if re.search("(礫|砂利|玉石)", s): return "sand_gravelly"
        return "sand"
    return "other"
