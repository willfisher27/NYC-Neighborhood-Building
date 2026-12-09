import { useMemo } from 'react'
import type { NtaIndexRow } from '../types'

// Neighborhood dropdown grouped by borough; choosing one opens that neighborhood.
export function NeighborhoodPicker({ index, value }: { index: NtaIndexRow[]; value: string }) {
  const byBorough = useMemo(() => {
    const g: Record<string, NtaIndexRow[]> = {}
    for (const r of index.filter((r) => !r.non_residential)) (g[r.borough] ??= []).push(r)
    return g
  }, [index])
  return (
    <label className="picker">
      <span>Neighborhood</span>
      <select value={value} onChange={(e) => e.target.value && (window.location.hash = e.target.value)}>
        {!value && <option value="">Choose a neighborhood…</option>}
        {Object.entries(byBorough).map(([boro, rows]) => (
          <optgroup key={boro} label={boro}>
            {rows.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </label>
  )
}
