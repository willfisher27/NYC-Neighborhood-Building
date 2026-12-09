import { memo } from 'react'
import type { ReactElement } from 'react'

// Decorative skyline behind the page (aria-hidden, no pointer events). Content cards stay opaque so
// charts, tables and the map read on a plain surface. Motion: the far skyline drifts, a few windows
// light up, two cranes swing. All of it stops under prefers-reduced-motion (index.css).

const W = 1600 // one tile of skyline; the far layer shows two side by side and slides one tile

function rng(seed: number) {
  let s = seed
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296
    return s / 4294967296
  }
}

type Bldg = { x: number; w: number; h: number }

function skyline(seed: number, minH: number, maxH: number, minW: number, maxW: number): Bldg[] {
  const r = rng(seed)
  const out: Bldg[] = []
  let x = 0
  while (x < W) {
    const w = Math.round(minW + r() * (maxW - minW))
    const h = Math.round(minH + r() ** 1.6 * (maxH - minH))
    out.push({ x, w: Math.min(w, W - x), h })
    x += w + Math.round(r() * 6)
  }
  return out
}

const FAR = skyline(7, 60, 230, 30, 80)
const NEAR = skyline(42, 70, 300, 50, 120)
const H = 320 // viewBox height

function FarLayer() {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="sky-far-tile">
      {FAR.map((b, i) => (
        <rect key={i} x={b.x} y={H - b.h} width={b.w} height={b.h} />
      ))}
    </svg>
  )
}

function NearLayer() {
  const r = rng(99)
  const windows: ReactElement[] = []
  NEAR.forEach((b, bi) => {
    const cols = Math.max(1, Math.floor((b.w - 8) / 14))
    const rows = Math.floor((b.h - 16) / 18)
    const x0 = b.x + (b.w - cols * 14 + 6) / 2
    for (let row = 0; row < rows; row++)
      for (let c = 0; c < cols; c++) {
        const v = r()
        if (v > 0.32) continue // most windows dark
        const twinkle = v < 0.035
        windows.push(
          <rect
            key={`${bi}-${row}-${c}`}
            className={twinkle ? 'win twinkle' : 'win'}
            style={twinkle ? { animationDelay: `${(r() * 24).toFixed(1)}s` } : undefined}
            x={x0 + c * 14}
            y={H - b.h + 12 + row * 18}
            width={8}
            height={10}
          />,
        )
      }
  })
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="sky-near">
      <g className="bldgs">
        {NEAR.map((b, i) => (
          <rect key={i} className="rise" style={{ animationDelay: `${(i % 9) * 0.08}s` }} x={b.x} y={H - b.h} width={b.w} height={b.h} />
        ))}
      </g>
      <g className="windows">{windows}</g>
      <Crane x={330} base={H} height={250} delay={0} />
      <Crane x={1130} base={H} height={210} delay={-9} />
    </svg>
  )
}

// A tower crane: mast plus a jib that swings slowly (housing going up)
function Crane({ x, base, height, delay }: { x: number; base: number; height: number; delay: number }) {
  const top = base - height
  return (
    <g className="crane">
      <rect x={x - 3} y={top} width={6} height={height} />
      <g className="jib" style={{ transformOrigin: `${x}px ${top}px`, animationDelay: `${delay}s` }}>
        <rect x={x - 40} y={top - 4} width={150} height={5} />
        <rect x={x - 46} y={top - 6} width={14} height={10} />
        <line x1={x + 90} y1={top + 1} x2={x + 90} y2={top + 60} />
        <rect x={x + 84} y={top + 60} width={12} height={8} />
      </g>
    </g>
  )
}

export const CityBackdrop = memo(function CityBackdrop() {
  return (
    <div className="city-backdrop" aria-hidden="true">
      <div className="sky-far">
        <FarLayer />
        <FarLayer />
      </div>
      <NearLayer />
    </div>
  )
})
