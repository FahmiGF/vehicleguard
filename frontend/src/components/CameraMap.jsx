import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

export default function CameraMap({ cameras = [], height = 340 }) {
  const points = cameras.filter((camera) => camera.lat != null && camera.lon != null)
  const center = points.length
    ? [points[0].lat, points[0].lon]
    : [-7.2575, 112.7521]

  return (
    <div className="overflow-hidden rounded-xl border border-white/[0.06]" style={{ height }}>
      <MapContainer center={center} zoom={11} scrollWheelZoom={false} style={{ height: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        />
        {points.map((camera) => {
          const active = camera.active_status && camera.permission_status === 'APPROVED'
          return (
            <CircleMarker
              key={camera.id}
              center={[camera.lat, camera.lon]}
              radius={8}
              pathOptions={{
                color: active ? '#22d3ee' : '#f59e0b',
                fillColor: active ? '#22d3ee' : '#f59e0b',
                fillOpacity: 0.35,
                weight: 2,
              }}
            >
              <Popup>
                <div className="text-xs">
                  <p className="font-semibold">{camera.camera_name}</p>
                  <p className="mt-1 opacity-70">{camera.camera_code}</p>
                  <p className="mt-1 opacity-70">{camera.location_label}</p>
                  <p className="mt-1 opacity-70">
                    {camera.permission_status} · retensi {camera.retention_days} hari
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          )
        })}
      </MapContainer>
    </div>
  )
}
