import type { ReactNode } from 'react'

/** Required on every layer: what the numbers leave out (CLAUDE.md "Honest about gaps"). */
export function GapsNote({ children }: { children: ReactNode }) {
  return (
    <aside className="gaps" aria-label="What this doesn't show">
      <h4>What this doesn't show</h4>
      <ul>{children}</ul>
    </aside>
  )
}

export function Source({ children }: { children: ReactNode }) {
  return <p className="source">{children}</p>
}

/** Collapsible accessible data table under each chart. */
export function DataTable({
  caption,
  columns,
  rows,
}: {
  caption: string
  columns: string[]
  rows: (string | number)[][]
}) {
  return (
    <details className="table-view">
      <summary>Show the numbers as a table</summary>
      <div className="table-scroll">
        <table>
          <caption>{caption}</caption>
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c} scope="col">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                {r.map((v, j) => (j === 0 ? <th key={j} scope="row">{v}</th> : <td key={j}>{v}</td>))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

export function Legend({ items }: { items: { label: string; color: string; ring?: boolean }[] }) {
  return (
    <ul className="legend">
      {items.map((i) => (
        <li key={i.label}>
          <span
            className={i.ring ? 'swatch ring' : 'swatch'}
            style={i.ring ? { borderColor: i.color } : { background: i.color }}
            aria-hidden
          />
          {i.label}
        </li>
      ))}
    </ul>
  )
}
