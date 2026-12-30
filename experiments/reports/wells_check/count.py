"""全国地下水資料台帳の福岡市分（市区町村コード 40130〜40137）を数える。
地層: 国交省 F9/data/40.zip、位置: 2003 年版 (shiwaku/mlit-groundwater-well-registry output/f9_wells_2003.csv)"""
import io, json, re, zipfile
import numpy as np, pandas as pd
t = zipfile.ZipFile('data/wells/40.zip').read('40.dat').decode('cp932', 'replace')
a = pd.read_csv(io.StringIO(t), sep='\t', dtype=str, quoting=3)
b = pd.read_csv('data/wells/f9_wells_2003.csv', dtype=str)
isf = lambda d: d[(pd.to_numeric(d.PREF, errors='coerce') == 40) & pd.to_numeric(d.CITY, errors='coerce').between(130, 137)].copy()
a, b = isf(a), isf(b)
ROCK = re.compile('岩|頁|礫岩|砂岩|花崗|真砂|まさ|マサ')
def rock(g):
    if not isinstance(g, str): return np.nan
    p = g.split('|'); top = 0.0
    for i in range(0, len(p) - 2, 3):
        if ROCK.search(p[i + 2]) and not re.search('岩塊|転石|玉石', p[i + 2]): return top
        try: top = float(p[i])
        except ValueError: return np.nan
    return np.nan
a['rock'] = a.GEOLOGY.map(rock)
key = lambda d: d.ADR.fillna('').str.strip() + '|' + pd.to_numeric(d.DEP, errors='coerce').round(1).astype(str) + '|' + d.START.fillna('')
a['k'], b['k'] = key(a), key(b)
b1 = b.drop_duplicates('k', keep=False); a1 = a.drop_duplicates('k', keep=False)
m = a1.merge(b1[['k', 'LON', 'LAT', 'POS_QUALITY', 'ADR_DIST_KM']], on='k')
g = m[m.GEOLOGY.notna()]; u = g[g.POS_QUALITY == 'unique']
sec = lambda s: ((s.astype(float) * 3600) % 60)
r = dict(現行版=len(a), 地層あり=int(a.GEOLOGY.notna().sum()), 岩の上面あり=int(a.rock.notna().sum()), 版2003=len(b),
  つながった=len(m), つながり地層あり=len(g), うち位置unique=len(u), うち岩の上面あり=int(u.rock.notna().sum()),
  岩の上面_中央値=float(u.rock.median()), 掘った年代=a.NEN.astype(float).floordiv(10).mul(10).value_counts().sort_index().to_dict())
json.dump(r, open('experiments/reports/wells_check/count.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(r, ensure_ascii=False, indent=1))
print(u[['ADR','DEP','rock','ADR_DIST_KM','LON','LAT','GEOLOGY']].head(12).to_string(max_colwidth=110))
