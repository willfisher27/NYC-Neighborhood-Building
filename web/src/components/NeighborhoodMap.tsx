import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
// MapLibre 6 runs its tile worker from a separate module; let Vite bundle it (with its shared chunk).
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import { fmtDate, fmtPct, fmtSigned, fmtSqft } from '../format'
import {
  STAGE_COLOR,
  UNDERUSED_GROUP,
  UNDERUSED_GROUP_COLOR,
  UNDERUSED_GROUP_LABEL,
} from '../theme'
import type { Neighborhood } from '../types'
import { Legend } from './Common'

maplibregl.setWorkerUrl(workerUrl)

// Free, keyless vector basemap (OpenFreeMap). See docs/decisions.md.
const BASEMAP = 'https://tiles.openfreemap.org/styles/positron'

type Layer = 'pipeline' | 'underused'

function bounds(g: GeoJSON.Geometry): maplibregl.LngLatBoundsLike {
  const b = new maplibregl.LngLatBounds()
  const walk = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === 'number') b.extend(c as [number, number])
    else if (Array.isArray(c)) c.forEach(walk)
  }
  walk((g as GeoJSON.Polygon).coordinates)
  return b
}

function toFeatures(n: Neighborhood) {
  const pipeline: GeoJSON.FeatureCollection = {
    type: 'FeatureCollection',
    features: n.pipeline.projects
      .filter((p) => p.lat != null && p.lon != null)
      .map((p) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [p.lon!, p.lat!] },
        properties: {
          title: p.address || 'Unknown address',
          body: `${p.type} · ${fmtSigned(p.units)} homes · filed ${fmtDate(p.filed)}`,
          color: STAGE_COLOR[p.stage],
          size: Math.abs(p.units),
        },
      })),
  }
  const underused: GeoJSON.FeatureCollection = {
    type: 'FeatureCollection',
    features: n.underused.lots
      .filter((l) => l.lat != null && l.lon != null)
      .map((l) => {
        const group = UNDERUSED_GROUP[l.category]
        return {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [l.lon!, l.lat!] },
          properties: {
            title: l.address || `Lot ${l.bbl}`,
            body: `${n.underused.summary.find((s) => s.category === l.category)?.label} · ${l.zonedist1} · ${fmtSqft(
              l.lotarea,
            )} lot · ${fmtPct(l.pct_built)} built · ${fmtSqft(l.unused_area)} unbuilt allowed`,
            color: UNDERUSED_GROUP_COLOR[group],
            size: l.unused_area,
          },
        }
      }),
  }
  const recent: GeoJSON.FeatureCollection = {
    type: 'FeatureCollection',
    features: n.recent.projects
      .filter((p) => p.lat != null && p.lon != null)
      .map((p) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [p.lon!, p.lat!] },
        properties: {
          title: `${p.address || 'Unknown address'} (recent filing, not yet verified)`,
          body: `${p.type} · ${fmtSigned(p.units)} homes · filed ${fmtDate(p.filed)}`,
          color: STAGE_COLOR[p.stage],
          size: Math.abs(p.units),
        },
      })),
  }
  return { pipeline, underused, recent }
}

export function NeighborhoodMap({ n }: { n: Neighborhood }) {
  const el = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const [layer, setLayer] = useState<Layer>('pipeline')
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!el.current) return
    let m: maplibregl.Map
    try {
      m = new maplibregl.Map({
        container: el.current,
        style: BASEMAP,
        bounds: bounds(n.boundary),
        fitBoundsOptions: { padding: 24 },
        attributionControl: { compact: true },
      })
    } catch (err) {
      // e.g. no WebGL2. Everything on the map is also in the tables below.
      console.warn('Map unavailable:', err)
      setFailed(true)
      return
    }
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    m.on('load', () => {
      m.addSource('boundary', { type: 'geojson', data: { type: 'Feature', geometry: n.boundary, properties: {} } })
      m.addLayer({ id: 'boundary-fill', type: 'fill', source: 'boundary', paint: { 'fill-color': '#257de0', 'fill-opacity': 0.04 } })
      m.addLayer({ id: 'boundary-line', type: 'line', source: 'boundary', paint: { 'line-color': '#191919', 'line-width': 2, 'line-dasharray': [2, 1] } })
      const empty: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: [] }
      for (const id of ['pipeline', 'recent', 'underused'] as const) {
        m.addSource(id, { type: 'geojson', data: empty })
        const ring = id === 'recent'
        m.addLayer({
          id,
          type: 'circle',
          source: id,
          paint: {
            'circle-color': ring ? '#ffffff' : ['get', 'color'],
            'circle-radius':
              id !== 'underused'
                ? ['interpolate', ['linear'], ['sqrt', ['get', 'size']], 0, 4, 10, 8, 30, 18]
                : ['interpolate', ['linear'], ['sqrt', ['get', 'size']], 0, 4, 100, 7, 400, 16],
            'circle-stroke-color': ring ? ['get', 'color'] : '#ffffff',
            'circle-stroke-width': ring ? 2.5 : 1.5,
            'circle-opacity': ring ? 0.85 : 0.9,
          },
        })
        m.on('mouseenter', id, () => (m.getCanvas().style.cursor = 'pointer'))
        m.on('mouseleave', id, () => (m.getCanvas().style.cursor = ''))
        m.on('click', id, (e) => {
          const f = e.features?.[0]
          if (!f) return
          const div = document.createElement('div')
          const t = document.createElement('strong')
          t.textContent = String(f.properties.title)
          const b = document.createElement('div')
          b.textContent = String(f.properties.body)
          div.append(t, b)
          new maplibregl.Popup({ closeButton: true, maxWidth: '280px' }).setLngLat(e.lngLat).setDOMContent(div).addTo(m)
        })
      }
      setReady(true)
    })
    map.current = m
    return () => {
      m.remove()
      map.current = null
      setReady(false)
    }
  }, [n])

  useEffect(() => {
    const m = map.current
    if (!m || !ready) return
    const { pipeline, underused, recent } = toFeatures(n)
    ;(m.getSource('pipeline') as maplibregl.GeoJSONSource).setData(pipeline)
    ;(m.getSource('recent') as maplibregl.GeoJSONSource).setData(recent)
    ;(m.getSource('underused') as maplibregl.GeoJSONSource).setData(underused)
    m.setLayoutProperty('pipeline', 'visibility', layer === 'pipeline' ? 'visible' : 'none')
    m.setLayoutProperty('recent', 'visibility', layer === 'pipeline' ? 'visible' : 'none')
    m.setLayoutProperty('underused', 'visibility', layer === 'underused' ? 'visible' : 'none')
  }, [n, layer, ready])

  const legend =
    layer === 'pipeline'
      ? [
          ...n.pipeline.stages.map((s) => ({ label: s.label, color: STAGE_COLOR[s.stage] })),
          { label: 'Recent filing (not yet verified)', color: STAGE_COLOR.under_review, ring: true },
        ]
      : (Object.keys(UNDERUSED_GROUP_LABEL) as (keyof typeof UNDERUSED_GROUP_LABEL)[]).map((k) => ({
          label: UNDERUSED_GROUP_LABEL[k],
          color: UNDERUSED_GROUP_COLOR[k],
        }))

  return (
    <section id="map" aria-labelledby="map-h">
      <h2 id="map-h" className="visually-hidden">Map of {n.name}</h2>
      <fieldset className="segmented">
        <legend className="visually-hidden">What to show on the map</legend>
        <label>
          <input type="radio" name="layer" checked={layer === 'pipeline'} onChange={() => setLayer('pipeline')} /> Coming soon
        </label>
        <label>
          <input type="radio" name="layer" checked={layer === 'underused'} onChange={() => setLayer('underused')} /> Underused lots
        </label>
      </fieldset>
      {failed && (
        <p className="map-fallback" role="status">
          The map can't load in this browser (it needs WebGL2). Everything shown on the map is also listed in the
          tables below.
        </p>
      )}
      <div ref={el} hidden={failed} className="map" aria-label={`Map of ${n.name}. The same information is in the tables on this page.`} role="region" />
      <Legend items={legend} />
      <p className="source">
        {layer === 'pipeline' ? 'Larger dots = more homes. ' : 'Larger dots = more unbuilt floor area allowed. '}
        Tap a dot for details. Dashed line: neighborhood boundary (2020 NTA), which may not match how residents define the
        area.
      </p>
    </section>
  )
}
