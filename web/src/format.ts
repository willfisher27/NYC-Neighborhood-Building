const int = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

export const fmtInt = (n: number | null | undefined) => (n == null ? '—' : int.format(Math.round(n)))
export const fmtSigned = (n: number) => (n > 0 ? `+${fmtInt(n)}` : fmtInt(n))
export const fmtCompact = (n: number | null | undefined) => (n == null ? '—' : compact.format(n))
export const fmtPct = (p: number | null | undefined, digits = 0) =>
  p == null ? '—' : `${(p * 100).toFixed(digits)}%`
export const fmtSqft = (n: number | null | undefined) => (n == null ? '—' : `${fmtCompact(n)} sq ft`)
export const fmtAcres = (n: number | null | undefined) =>
  n == null ? '—' : `${n < 10 ? n.toFixed(1) : int.format(n)} acres`
export const fmtDate = (iso: string | null | undefined) =>
  iso
    ? new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
      })
    : '—'
export const units = (n: number) => `${fmtInt(Math.abs(n))} ${Math.abs(n) === 1 ? 'home' : 'homes'}`
