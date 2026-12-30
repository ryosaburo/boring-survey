import { useEffect, useMemo, useState } from 'react'
import L from 'leaflet'
import 'leaflet.markercluster'
import MarkerClusterGroup from 'react-leaflet-cluster'
import { CircleMarker, MapContainer, Marker, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import 'react-leaflet-cluster/dist/assets/MarkerCluster.css'
import 'react-leaflet-cluster/dist/assets/MarkerCluster.Default.css'
import './App.css'

// ---- データの形（scripts/export_app_data.py が書き出す public/data/） ----
type Hole = {
  id: string
  src: string
  lat: number
  lon: number
  name: string
  year: string | number | null
  total: number | null
  support: number | null
  reached: number | null
  maxSpt: number | null
  pdf: string | null
  pos: string | null
}
type GridPt = { lat: number; lon: number; ward: string; pred: number; lo: number; hi: number; dmin: number }
type Detail = { layers: [number, number, string, string | null][]; spt: [number, number | null][]; gw_m: number | null; elev_m: number | null }
type Pick = { kind: 'point'; lat: number; lon: number; label?: string } | { kind: 'hole'; hole: Hole }

const DATA = `${import.meta.env.BASE_URL}data/`
const KY = 110.95
const KX = 111.32 * Math.cos((33.6 * Math.PI) / 180)

// 支持層の深さの色（浅い = 明るい、深い = 濃い）
const BANDS: [number, string, string][] = [
  [5, '#fff3c4', '5 m 未満'],
  [10, '#fdd08a', '5〜10'],
  [15, '#f9a65a', '10〜15'],
  [20, '#e9773d', '15〜20'],
  [30, '#c24a2c', '20〜30'],
  [Infinity, '#7d2a1f', '30 m 以上'],
]
const colorOf = (d: number) => BANDS.find(([max]) => d < max)![1]
const rgbOf = (d: number) => {
  const h = colorOf(d)
  return [1, 3, 5].map((k) => parseInt(h.slice(k, k + 2), 16))
}

// 250 m の格子を 1 枚の画像にして重ねる。欠けた点（その点の 5 m 標高が無く推定していない点）は、
// まわり 8 点のうち 4 点以上に推定があれば、その平均で埋める。画像はブラウザがなめらかに拡大する。
function GridOverlay({ grid, opacity }: { grid: GridPt[]; opacity: number }) {
  const map = useMap()
  useEffect(() => {
    if (!grid.length) return
    const lats = [...new Set(grid.map((g) => g.lat))].sort((a, b) => b - a)
    const lons = [...new Set(grid.map((g) => g.lon))].sort((a, b) => a - b)
    const dLat = (lats[0] - lats[lats.length - 1]) / (lats.length - 1)
    const dLon = (lons[lons.length - 1] - lons[0]) / (lons.length - 1)
    const H = lats.length
    const W = lons.length
    const v = new Float32Array(W * H).fill(NaN)
    for (const g of grid) {
      const r = Math.round((lats[0] - g.lat) / dLat)
      const c = Math.round((g.lon - lons[0]) / dLon)
      v[r * W + c] = g.pred
    }
    const filled = v.slice()
    for (let r = 0; r < H; r++) for (let c = 0; c < W; c++) {
      if (!Number.isNaN(v[r * W + c])) continue
      let s = 0, n = 0
      for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
        const rr = r + dr, cc = c + dc
        if ((dr || dc) && rr >= 0 && rr < H && cc >= 0 && cc < W && !Number.isNaN(v[rr * W + cc])) { s += v[rr * W + cc]; n++ }
      }
      if (n >= 4) filled[r * W + c] = s / n
    }
    const cv = document.createElement('canvas')
    cv.width = W
    cv.height = H
    const ctx = cv.getContext('2d')!
    const img = ctx.createImageData(W, H)
    filled.forEach((d, k) => {
      if (Number.isNaN(d)) return
      const [R, G, B] = rgbOf(d)
      img.data.set([R, G, B, 255], k * 4)
    })
    ctx.putImageData(img, 0, 0)
    const bounds: L.LatLngBoundsExpression = [
      [lats[H - 1] - dLat / 2, lons[0] - dLon / 2],
      [lats[0] + dLat / 2, lons[W - 1] + dLon / 2],
    ]
    const layer = L.imageOverlay(cv.toDataURL(), bounds, { opacity, interactive: false, className: 'grid-image' }).addTo(map)
    return () => { layer.remove() }
  }, [grid, map, opacity])
  return null
}

const SOIL: [RegExp, string, string][] = [
  [/盛土|埋土|表土|耕作土/, '#c9b79c', '盛土・表土'],
  [/風化|まさ|マサ/, '#b08a6e', '風化岩・まさ土'],
  [/岩|頁岩|花崗|片岩|凝灰/, '#7b6f69', '岩'],
  [/腐植|有機|泥炭/, '#5d5243', '腐植土'],
  [/礫/, '#d6b56b', '礫'],
  [/粘|シルト/, '#8fa7b8', '粘性土'],
  [/砂/, '#e8d590', '砂'],
]
const soilOf = (s: string) => SOIL.find(([re]) => re.test(s)) ?? [/./, '#cfcfcf', 'その他']

const distKm = (a: { lat: number; lon: number }, b: { lat: number; lon: number }) =>
  Math.hypot((a.lat - b.lat) * KY, (a.lon - b.lon) * KX)

function useData() {
  const [holes, setHoles] = useState<Hole[]>([])
  const [grid, setGrid] = useState<GridPt[]>([])
  const [sources, setSources] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  useEffect(() => {
    Promise.all([
      fetch(`${DATA}holes.json`).then((r) => r.json()),
      fetch(`${DATA}grid.json`).then((r) => r.json()),
      fetch(`${DATA}sources.json`).then((r) => r.json()),
    ])
      .then(([h, g, s]) => {
        setHoles(
          h.rows.map((r: unknown[]) => ({
            id: r[0], src: r[1], lat: r[2], lon: r[3], name: r[4], year: r[5], total: r[6],
            support: r[7], reached: r[8], maxSpt: r[9], pdf: r[10], pos: r[11],
          }) as Hole),
        )
        const c: string[] = g.columns
        const i = (k: string) => c.indexOf(k)
        setGrid(
          g.rows.map((r: (number | string)[]) => ({
            lat: r[i('lat')], lon: r[i('lon')], ward: r[i('ward')], pred: r[i('pred_m')],
            lo: r[i('lo_m')], hi: r[i('hi_m')], dmin: r[i('dmin_km')],
          }) as GridPt),
        )
        setSources(s)
      })
      .catch(() => setError('データを読めませんでした（public/data/ が無い可能性）'))
  }, [])
  return { holes, grid, sources, error }
}

function holeIcon(h: Hole) {
  const fill = h.reached === 1 && h.support != null ? colorOf(h.support) : '#ffffff'
  return L.divIcon({
    className: 'borehole-marker-wrap',
    html: `<span class="borehole-marker" style="background:${fill}"></span>`,
    iconSize: [18, 18],
    iconAnchor: [9, 9],
  })
}

function createClusterIcon(cluster: L.MarkerCluster) {
  const count = cluster.getChildCount()
  const size = count >= 50 ? 'large' : count >= 10 ? 'medium' : 'small'
  return L.divIcon({
    html: `<div><span>${count}</span></div>`,
    className: `marker-cluster marker-cluster-${size}`,
    iconSize: L.point(40, 40),
  })
}

function ClickToPick({ onPick }: { onPick: (p: Pick) => void }) {
  useMapEvents({ click: (e) => onPick({ kind: 'point', lat: e.latlng.lat, lon: e.latlng.lng }) })
  return null
}

function FlyTo({ pick }: { pick: Pick | null }) {
  const map = useMap()
  useEffect(() => {
    if (pick?.kind === 'point' && pick.label) map.flyTo([pick.lat, pick.lon], 15, { duration: 0.8 })
  }, [pick, map])
  return null
}

function Column({ d, hole }: { d: Detail; hole: Hole }) {
  const bottom = Math.max(hole.total ?? 0, ...d.layers.map((l) => l[1] ?? 0), ...d.spt.map((s) => s[0]), 5)
  const H = 300
  const y = (m: number) => 14 + (m / bottom) * (H - 24)
  const ticks = Array.from({ length: Math.floor(bottom / 5) + 1 }, (_, k) => k * 5)
  const used = new Map<string, string>()
  d.layers.forEach((l) => {
    const s = soilOf(l[2] ?? '')
    used.set(s[2], s[1])
  })
  return (
    <div className="column-wrap">
      <svg viewBox={`0 0 260 ${H}`} className="column" role="img" aria-label="柱状図と N 値">
        <text x="40" y="9" className="ax">土質</text>
        <text x="120" y="9" className="ax">N 値（0〜50）</text>
        {ticks.map((t) => (
          <g key={t}>
            <line x1="34" x2="250" y1={y(t)} y2={y(t)} className="grid" />
            <text x="30" y={y(t) + 3} className="ax" textAnchor="end">{t}</text>
          </g>
        ))}
        {d.layers.map((l, k) => (
          <rect key={k} x="40" width="60" y={y(l[0])} height={Math.max(1, y(l[1]) - y(l[0]))} fill={soilOf(l[2] ?? '')[1]}>
            <title>{`${l[0]}〜${l[1]} m ${l[2]}`}</title>
          </rect>
        ))}
        {d.spt.map(([m, n], k) => (
          <rect key={k} x="120" y={y(m) - 3} height="6" width={Math.min(n ?? 0, 50) * 2.6} className={(n ?? 0) >= 50 ? 'nbar hard' : 'nbar'}>
            <title>{`${m} m  N=${n}`}</title>
          </rect>
        ))}
        {hole.reached === 1 && hole.support != null && (
          <g>
            <line x1="36" x2="252" y1={y(hole.support)} y2={y(hole.support)} className="support" />
            <text x="250" y={y(hole.support) - 4} textAnchor="end" className="support-label">支持層 {hole.support} m</text>
          </g>
        )}
        {d.gw_m != null && <text x="104" y={y(d.gw_m) + 3} className="gw">▽水位</text>}
      </svg>
      <div className="soil-key">
        {[...used].map(([name, col]) => (
          <span key={name}><i style={{ background: col }} />{name}</span>
        ))}
      </div>
    </div>
  )
}

function HolePanel({ hole, sources }: { hole: Hole; sources: Record<string, string> }) {
  const [d, setD] = useState<Detail | null>(null)
  useEffect(() => {
    let live = true
    fetch(`${DATA}holes/${hole.id}.json`).then((r) => r.json()).then((x) => live && setD(x))
    return () => { live = false }
  }, [hole.id])
  return (
    <>
      <p className="eyebrow">ボーリング孔（実測）</p>
      <h2 className="panel-title">{hole.name}</h2>
      <div className="big-row">
        <div>
          <b>{hole.reached === 1 && hole.support != null ? `${hole.support} m` : '届いていない'}</b>
          <span>支持層の深さ{hole.reached !== 1 && hole.maxSpt != null ? `（${hole.maxSpt} m まで調べた）` : ''}</span>
        </div>
        <div><b>{hole.total ?? '—'} m</b><span>掘った深さ</span></div>
      </div>
      {d ? <Column d={d} hole={hole} /> : <p className="muted">柱状図を読み込み中…</p>}
      <dl className="facts">
        <dt>調査の年</dt><dd>{hole.year ?? '—'}</dd>
        <dt>出典</dt><dd>{sources[hole.src] ?? hole.src}</dd>
        <dt>位置</dt><dd>{hole.pos === 'address' ? '住所から求めたおおよその位置（同じ調査の孔は同じ点に重なる）' : hole.pos === 'manual' ? '柱状図の記載・施設名・住所をもとに、手で補った位置' : '柱状図に書かれた緯度・経度'}</dd>
      </dl>
      {hole.pdf && <a className="pdf" href={hole.pdf} target="_blank" rel="noreferrer">元の柱状図（PDF）を開く</a>}
      <p className="muted small">支持層 = N 値 50 以上が下 3 m も続く最初の深さ。</p>
    </>
  )
}

// 現場で 1 本目を掘った後の推定。係数と幅は experiments/reports/test_check/first_hole_app.py で、
// 同じ工事の 10〜100 m 離れた 2 本（65 工事）から決めた。
const FIRST_W = 0.75
const FIRST_HALF = 4.1

function FirstHole({ pred }: { pred: number }) {
  const [text, setText] = useState('')
  const z = Number(text.normalize('NFKC').trim())
  const filled = text.trim() !== ''
  const ok = filled && Number.isFinite(z) && z > 0 && z <= 100
  const next = (1 - FIRST_W) * pred + FIRST_W * z
  return (
    <section className="first-hole">
      <h3 className="sub">この現場で 1 本目を掘ったら</h3>
      <label>
        1 本目の支持層の深さ
        <input type="text" inputMode="decimal" value={text} onChange={(e) => setText(e.target.value)} placeholder="例 12.5" /> m
      </label>
      {filled && !ok && <p className="warn">0 より大きく 100 以下の数字を入れてください。</p>}
      {ok && (
        <p className="first-out" role="status">
          2 本目の推定 <b>{next.toFixed(1)} m</b>
          <span>80% の確率で {Math.max(0, next - FIRST_HALF).toFixed(0)}〜{(next + FIRST_HALF).toFixed(0)} m の間</span>
        </p>
      )}
      <p className="muted small">1 本目から 100 m 以内の場所に使えます。支持層に届いた場合だけ入れてください。</p>
    </section>
  )
}

function PointPanel({ p, grid, holes, onHole }: { p: { lat: number; lon: number; label?: string }; grid: GridPt[]; holes: Hole[]; onHole: (h: Hole) => void }) {
  const g = useMemo(() => {
    let best: GridPt | null = null
    let bd = Infinity
    for (const q of grid) {
      const dd = distKm(p, q)
      if (dd < bd) { bd = dd; best = q }
    }
    return best && bd < 0.3 ? best : null
  }, [p, grid])
  const near = useMemo(
    () => holes.filter((h) => h.reached === 1 && h.support != null)
      .map((h) => ({ h, d: distKm(p, h) }))
      .sort((a, b) => a.d - b.d)
      .slice(0, 5),
    [p, holes],
  )
  return (
    <>
      <p className="eyebrow">選んだ地点の推定{p.label ? `：${p.label}` : ''}</p>
      {g ? (
        <>
          <div className="estimate">
            <b>{g.pred.toFixed(1)}</b><span>m</span>
          </div>
          <p className="range">支持層の深さの推定。80% の確率で <strong>{g.lo.toFixed(0)}〜{g.hi.toFixed(0)} m</strong> の間</p>
          <div className="range-bar" aria-hidden>
            <i style={{ left: `${Math.min(100, (g.lo / 50) * 100)}%`, width: `${Math.min(100, ((g.hi - g.lo) / 50) * 100)}%` }} />
            <em style={{ left: `${Math.min(100, (g.pred / 50) * 100)}%` }} />
          </div>
          <div className="range-scale"><span>0</span><span>25</span><span>50 m</span></div>
          <dl className="facts">
            <dt>区</dt><dd>{g.ward}</dd>
            <dt>一番近い孔</dt><dd>{(g.dmin * 1000).toFixed(0)} m 先（福岡市内）</dd>
          </dl>
          {g.dmin > 1 && <p className="warn">近くに孔が無いので、推定の外れが大きいことがあります。</p>}
          <FirstHole key={`${p.lat},${p.lon}`} pred={g.pred} />
        </>
      ) : (
        <p className="warn">ここは推定の範囲（福岡市の陸地）の外です。</p>
      )}
      <h3 className="sub">近くで実際に測った孔</h3>
      <ul className="near">
        {near.map(({ h, d }) => (
          <li key={h.id}>
            <button type="button" onClick={() => onHole(h)}>
              <i style={{ background: colorOf(h.support!) }} />
              <span className="near-name">{h.name}</span>
              <span className="near-num">{h.support} m<small>{(d * 1000).toFixed(0)} m 先</small></span>
            </button>
          </li>
        ))}
      </ul>
      <p className="muted small">推定は 250 m 間隔の格子の点の値です。参考の値で、地盤調査の代わりにはなりません。</p>
    </>
  )
}

function Search({ onFound }: { onFound: (p: Pick) => void }) {
  const [q, setQ] = useState('')
  const [msg, setMsg] = useState('')
  const go = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!q.trim()) return
    setMsg('検索中…')
    try {
      const r = await fetch(`https://msearch.gsi.go.jp/address-search/AddressSearch?q=${encodeURIComponent(q)}`)
      const a = await r.json()
      if (!a.length) { setMsg('見つかりませんでした'); return }
      const [lon, lat] = a[0].geometry.coordinates
      setMsg('')
      onFound({ kind: 'point', lat, lon, label: a[0].properties.title })
    } catch {
      setMsg('検索できませんでした')
    }
  }
  return (
    <form className="search" onSubmit={go} role="search">
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="住所で探す（例：福岡市中央区天神1丁目）" aria-label="住所" />
      <button type="submit">探す</button>
      {msg && <span className="search-msg">{msg}</span>}
    </form>
  )
}

function App() {
  const { holes, grid, sources, error } = useData()
  const [pick, setPick] = useState<Pick | null>(null)
  const [showGrid, setShowGrid] = useState(true)
  const [showHoles, setShowHoles] = useState(true)
  const markers = useMemo(
    () => holes.map((h) => (
      <Marker key={h.id} position={[h.lat, h.lon]} icon={holeIcon(h)} title={h.name}
        eventHandlers={{ click: () => setPick({ kind: 'hole', hole: h }) }} />
    )),
    [holes],
  )
  return (
    <main className="map-demo">
      <header className="map-header">
        <h1 className="brand-name">地層ノート</h1>
        <p className="header-location">福岡市の支持層の深さ</p>
        <Search onFound={setPick} />
        <p className="demo-count">
          <span className="demo-label">孔</span><strong>{holes.length.toLocaleString()}</strong>
          <span className="demo-label">推定の点</span><strong>{grid.length.toLocaleString()}</strong>
        </p>
      </header>

      <div className="body">
        <section className="map-stage" aria-label="支持層の深さの地図">
          <MapContainer center={[33.59, 130.4]} zoom={12} minZoom={10} maxZoom={18} scrollWheelZoom preferCanvas className="leaflet-map">
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {showGrid && <GridOverlay grid={grid} opacity={0.5} />}
            {showHoles && (
              <MarkerClusterGroup chunkedLoading maxClusterRadius={45} showCoverageOnHover={false} zoomToBoundsOnClick
                spiderfyOnMaxZoom iconCreateFunction={createClusterIcon} disableClusteringAtZoom={16}>
                {markers}
              </MarkerClusterGroup>
            )}
            {pick?.kind === 'point' && <CircleMarker center={[pick.lat, pick.lon]} radius={9} pathOptions={{ color: '#1d2b22', weight: 3, fillOpacity: 0 }} />}
            <ClickToPick onPick={setPick} />
            <FlyTo pick={pick} />
          </MapContainer>
          <div className="legend">
            <p>支持層の深さ</p>
            {BANDS.map(([, c, t]) => <span key={t}><i style={{ background: c }} />{t}</span>)}
            <span><i className="ring" />届いていない孔</span>
            <label><input type="checkbox" checked={showGrid} onChange={(e) => setShowGrid(e.target.checked)} />推定（250 m）</label>
            <label><input type="checkbox" checked={showHoles} onChange={(e) => setShowHoles(e.target.checked)} />孔（実測）</label>
          </div>
          {error && <p className="error">{error}</p>}
        </section>

        <aside className="panel">
          {!pick && (
            <>
              <p className="eyebrow">使い方</p>
              <h2 className="panel-title">地図を押すか、住所で探してください</h2>
              <p>色の面は、福岡市を 250 m 間隔に区切った点ごとの、支持層の深さの推定です。丸は実際に掘った孔で、押すと柱状図と N 値が出ます。</p>
              <p className="muted small">推定は参考の値で、正式な地盤調査の代わりにはなりません。</p>
            </>
          )}
          {pick?.kind === 'point' && <PointPanel p={pick} grid={grid} holes={holes} onHole={(h) => setPick({ kind: 'hole', hole: h })} />}
          {pick?.kind === 'hole' && <HolePanel hole={pick.hole} sources={sources} />}
          <footer className="credits">
            <p className="support-definition">
              支持層の深さ（本アプリの定義）：N 値 50 以上が始まり、その下 3 m も 50 以上が続く最初の深度（m）。
              薄い硬い層を支持層と誤って数えにくくするための便宜的な定義で、正式な設計・地盤判定基準ではありません。
            </p>
            <p className="support-definition">
              AI による読み取りには誤りが含まれる可能性があります。PDF がある場合は元 PDF を、ない場合も各出典元の公開情報を確認することをおすすめします。
            </p>
            出典：福岡市 地質調査（ボーリング）調査データ（CC BY）／国土地盤情報検索サイト（KuniJiban）の地盤情報／
            国土地理院（5 m 標高・地形分類・住所検索）／産業技術総合研究所 地質調査総合センター。推定は上のデータから作ったもの。Built with PriorLabs-TabPFN
          </footer>
        </aside>
      </div>
    </main>
  )
}

export default App
