// One-time MapLibre setup shared by every map on the site.
import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
// MapLibre 6 runs its tile worker from a separate module; let Vite bundle it (with its shared chunk).
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { Protocol } from 'pmtiles'

maplibregl.setWorkerUrl(workerUrl)
// Lot polygons are one PMTiles file on R2, read with HTTP range requests (D11, D14).
maplibregl.addProtocol('pmtiles', new Protocol().tile)

export { maplibregl }

// Free, keyless vector basemap (OpenFreeMap). See docs/decisions.md D18.
export const BASEMAP = 'https://tiles.openfreemap.org/styles/positron'

/** Popup with a bold title and one line of text (no HTML injection). */
export function popup(m: maplibregl.Map, at: maplibregl.LngLatLike, title: string, body: string) {
  const div = document.createElement('div')
  const t = document.createElement('strong')
  t.textContent = title
  const b = document.createElement('div')
  b.textContent = body
  div.append(t, b)
  new maplibregl.Popup({ closeButton: true, maxWidth: '280px' }).setLngLat(at).setDOMContent(div).addTo(m)
}
