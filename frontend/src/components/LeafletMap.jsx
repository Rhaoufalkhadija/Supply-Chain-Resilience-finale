import React, { useEffect, useRef } from 'react'
import L from 'leaflet'

export function LeafletMap({ points = [], geographicArea }) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)
  const layerRef = useRef(null)

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const defaultCenter = geographicArea
      ? [
          (geographicArea.latitude_range[0] + geographicArea.latitude_range[1]) / 2,
          (geographicArea.longitude_range[0] + geographicArea.longitude_range[1]) / 2,
        ]
      : [33.71, -118.21]

    const map = L.map(containerRef.current, {
      center: defaultCenter,
      zoom: 11,
      zoomControl: true,
    })

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      attribution: '&copy; OpenStreetMap &copy; CARTO',
      maxZoom: 18,
    }).addTo(map)

    layerRef.current = L.layerGroup().addTo(map)
    mapRef.current = map

    return () => {
      map.remove()
      mapRef.current = null
      layerRef.current = null
    }
  }, [geographicArea])

  useEffect(() => {
    const layer = layerRef.current
    const map = mapRef.current
    if (!layer || !map) return

    layer.clearLayers()

    if (geographicArea?.latitude_range && geographicArea?.longitude_range) {
      const bounds = [
        [geographicArea.latitude_range[0], geographicArea.longitude_range[0]],
        [geographicArea.latitude_range[1], geographicArea.longitude_range[1]],
      ]
      L.rectangle(bounds, {
        color: '#318CE7',
        weight: 1,
        dashArray: '4 4',
        fillOpacity: 0.04,
      }).addTo(layer)
    }

    points.forEach((pt) => {
      if (pt.latitude == null || pt.longitude == null) return
      const isAnomaly = pt.type === 'anomaly'
      const color = isAnomaly
        ? '#E05252'
        : pt.waiting_category === 'at_anchor'
        ? '#E5A33D'
        : '#20B8A5'

      const marker = L.circleMarker([pt.latitude, pt.longitude], {
        radius: isAnomaly ? 4.5 : 5.5,
        color,
        fillColor: color,
        fillOpacity: 0.72,
        weight: 1,
      })

      const popupHtml = isAnomaly
        ? `<div style="font-family:Inter,sans-serif;font-size:12px;color:#0B1220">
            <strong>Anomalie AIS (${pt.mmsi})</strong><br/>
            Statut: ${pt.navigation_status || 'N/A'}<br/>
            Vitesse: ${pt.speed_over_ground ?? 'N/A'} nds<br/>
            Score IF: ${pt.iforest_score !== undefined ? Number(pt.iforest_score).toFixed(4) : 'N/A'}<br/>
            Date: ${String(pt.timestamp || '').slice(0, 19)}
          </div>`
        : `<div style="font-family:Inter,sans-serif;font-size:12px;color:#0B1220">
            <strong>${pt.vessel_name || 'Navire'} (${pt.mmsi})</strong><br/>
            Catégorie: ${pt.waiting_category}<br/>
            Durée estimée: ${pt.estimated_duration_hours} h<br/>
            Qualité: ${pt.confidence_level}<br/>
            Début: ${String(pt.start_time || '').slice(0, 19)}
          </div>`

      marker.bindPopup(popupHtml)
      marker.addTo(layer)
    })
  }, [points, geographicArea])

  return (
    <div className="relative rounded-xl overflow-hidden border border-[#233554]">
      <div ref={containerRef} className="w-full h-[380px]" />
      <div className="absolute bottom-3 left-3 z-[400] bg-[#111C2E]/95 border border-[#233554] rounded-lg px-3 py-2 text-xs flex flex-wrap gap-3">
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#E5A33D]" /> Mouillage (at_anchor)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#20B8A5]" /> Quai / faible vitesse
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#E05252]" /> Anomalie Isolation Forest
        </span>
      </div>
    </div>
  )
}
