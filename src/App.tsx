import L from 'leaflet'
import 'leaflet.markercluster'
import MarkerClusterGroup from 'react-leaflet-cluster'
import { MapContainer, Marker, Popup, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import 'react-leaflet-cluster/dist/assets/MarkerCluster.css'
import 'react-leaflet-cluster/dist/assets/MarkerCluster.Default.css'
import './App.css'

type DemoArea = {
  name: string
  center: [number, number]
  count: number
  spread: [number, number]
}

type DemoBorehole = {
  id: string
  name: string
  area: string
  position: [number, number]
}

const DEMO_AREAS: DemoArea[] = [
  { name: '天神', center: [33.5902, 130.4017], count: 95, spread: [0.02, 0.026] },
  { name: '博多駅', center: [33.5897, 130.4208], count: 85, spread: [0.022, 0.03] },
  { name: '大濠公園', center: [33.588, 130.3763], count: 45, spread: [0.02, 0.025] },
  { name: '百道浜', center: [33.5932, 130.3518], count: 40, spread: [0.02, 0.03] },
  { name: '薬院', center: [33.5791, 130.4017], count: 50, spread: [0.018, 0.02] },
  { name: '香椎', center: [33.6601, 130.4444], count: 40, spread: [0.025, 0.03] },
  { name: '姪浜', center: [33.582, 130.326], count: 35, spread: [0.02, 0.026] },
  { name: '南区', center: [33.546, 130.426], count: 30, spread: [0.018, 0.024] },
  { name: '西新', center: [33.582, 130.362], count: 30, spread: [0.018, 0.02] },
]

function stableOffset(seed: number) {
  const value = Math.sin(seed * 12.9898) * 43758.5453
  return value - Math.floor(value) - 0.5
}

function createDemoBoreholes(): DemoBorehole[] {
  let sequence = 0

  return DEMO_AREAS.flatMap((area) =>
    Array.from({ length: area.count }, () => {
      sequence += 1
      const position: [number, number] = [
        area.center[0] + stableOffset(sequence * 2) * area.spread[0],
        area.center[1] + stableOffset(sequence * 2 + 1) * area.spread[1],
      ]

      return {
        id: `DEMO-${String(sequence).padStart(3, '0')}`,
        name: `サンプル地点 ${String(sequence).padStart(3, '0')}`,
        area: area.name,
        position,
      }
    }),
  )
}

const DEMO_BOREHOLES = createDemoBoreholes()

const boreholeIcon = L.divIcon({
  className: 'borehole-marker-wrap',
  html: '<span class="borehole-marker"></span>',
  iconSize: [20, 20],
  iconAnchor: [10, 10],
  popupAnchor: [0, -10],
})

function createClusterIcon(cluster: L.MarkerCluster) {
  const count = cluster.getChildCount()
  const size = count >= 50 ? 'large' : count >= 10 ? 'medium' : 'small'

  return L.divIcon({
    html: `<div><span>${count}</span></div>`,
    className: `marker-cluster marker-cluster-${size}`,
    iconSize: L.point(40, 40),
  })
}

function App() {
  return (
    <main className="map-demo">
      <header className="map-header">
        <h1 className="brand-name">地層ノート</h1>
        <p className="header-location">福岡市の地質調査地点</p>
        <p className="map-guide">円の件数を選ぶと拡大できます</p>
        <p className="demo-count">
          <span className="demo-label">架空データ</span>
          <strong>{DEMO_BOREHOLES.length} 地点</strong>
        </p>
      </header>

      <section className="map-stage" aria-label="ボーリング調査地点マップ">
        <MapContainer
          center={[33.59, 130.4]}
          zoom={11}
          minZoom={10}
          maxZoom={18}
          scrollWheelZoom
          className="leaflet-map"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <MarkerClusterGroup
            chunkedLoading
            maxClusterRadius={55}
            showCoverageOnHover={false}
            zoomToBoundsOnClick
            spiderfyOnMaxZoom
            iconCreateFunction={createClusterIcon}
          >
            {DEMO_BOREHOLES.map((borehole) => (
              <Marker
                key={borehole.id}
                position={borehole.position}
                icon={boreholeIcon}
                title={borehole.name}
              >
                <Popup>
                  <strong>{borehole.name}</strong>
                  <br />
                  {borehole.area}周辺
                  <br />
                  <small>表示確認用の架空地点</small>
                </Popup>
              </Marker>
            ))}
          </MarkerClusterGroup>
        </MapContainer>
      </section>
    </main>
  )
}

export default App
