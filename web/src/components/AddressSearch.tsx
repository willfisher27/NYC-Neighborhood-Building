import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { geocode, isBbl, rememberMatch } from '../lookup'
import type { GeocodeMatch } from '../lookup'

const go = (m: GeocodeMatch) => {
  rememberMatch(m)
  window.location.hash = `lot/${m.bbl}`
}

export function AddressSearch({ label = 'Look up an address' }: { label?: string }) {
  const id = useId()
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [choices, setChoices] = useState<GeocodeMatch[]>([])

  async function submit(e: FormEvent) {
    e.preventDefault()
    const text = q.trim()
    setChoices([])
    setMsg(null)
    if (text.length < 3) {
      setMsg('Type a street address, like "1 Java St, Brooklyn".')
      return
    }
    setBusy(true)
    try {
      const res = await geocode(isBbl(text.replace(/\D/g, '')) ? text.replace(/\D/g, '') : text)
      if (res.status === 'ok' && (res.matches.length === 1 || res.matches[0].exact)) go(res.matches[0])
      else if (res.status === 'ok') setChoices(res.matches)
      else if (res.status === 'unavailable')
        setMsg("Address lookup isn't working right now. Please try again in a minute.")
      else
        setMsg(
          "We couldn't find that address. Include the house number and borough or ZIP code, like \"109-20 71 Rd, Queens\".",
        )
    } catch {
      setMsg("Address lookup isn't working right now. Please try again in a minute.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="address-search">
      <form role="search" onSubmit={submit}>
        <label htmlFor={id}>{label}</label>
        <div className="search-row">
          <input
            id={id}
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="e.g. 1 Java St, Brooklyn"
            autoComplete="street-address"
            enterKeyHint="search"
          />
          <button type="submit" disabled={busy}>
            {busy ? 'Looking…' : 'Look up'}
          </button>
        </div>
      </form>
      <div aria-live="polite">
        {msg && <p className="search-msg">{msg}</p>}
        {choices.length > 0 && (
          <div className="search-choices">
            <p className="search-msg">Did you mean:</p>
            <ul>
              {choices.map((m) => (
                <li key={m.bbl}>
                  <button type="button" className="link-button" onClick={() => go(m)}>
                    {m.label}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}
