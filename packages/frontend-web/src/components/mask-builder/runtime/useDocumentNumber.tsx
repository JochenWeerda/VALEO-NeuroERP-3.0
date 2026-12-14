import { useEffect, useRef, useState } from 'react'
import { apiClient } from '@/lib/api-client'
import { Button } from '@/components/ui/button'
import { useNavigate } from '@/app/routing/typed-router'

type Reservation = { doc_number: string; number_reservation: string }

export function useDocumentNumber(kind: string | undefined, context: string) {
  const [result, setResult] = useState<{ context: string; value?: Reservation }>()
  const [attempt, retry] = useState(0)
  const saved = useRef<string>()
  useEffect(() => {
    if (!kind) return
    let disposed = false
    let held: Reservation | undefined
    const base = `/api/v1/docflow/numbers/${encodeURIComponent(kind)}`
    const release = () => {
      if (!held || saved.current === held.number_reservation) return
      void apiClient.post(`${base}/cancel`, held).catch(() => {
        console.warn('Rückgabe der Belegnummer konnte nicht bestätigt werden.')
      })
    }
    void apiClient.post<Reservation>(`${base}/reserve`, {}).then(({ data }) => {
      if (!data?.doc_number || !data.number_reservation) throw new Error('Reservierung fehlt')
      held = data
      if (disposed) release()
      else setResult({ context, value: data })
    }).catch(() => {
      if (!disposed) setResult({ context })
    })
    return () => { disposed = true; release() }
  }, [kind, context, attempt])
  const current = kind && result?.context === context ? result : undefined
  return {
    value: current?.value,
    failed: !!current && !current.value,
    retry: () => { setResult(undefined); retry(n => n + 1) },
    saved: () => { saved.current = current?.value?.number_reservation },
  }
}

export function OpenDraft({ kind }: { kind: string }) {
  const navigate = useNavigate()
  const [number, setNumber] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  return <form className="inline-flex items-center gap-2 ml-3" onSubmit={async event => {
    event.preventDefault()
    if (busy || !number.trim()) return
    setBusy(true)
    setError('')
    try {
      const { data } = await apiClient.get<{ id: string }>(`/api/v1/docflow/drafts/${encodeURIComponent(kind)}`,
        { params: { number: number.trim() } })
      if (!data?.id) throw new Error('Entwurf fehlt')
      navigate(`/belege/${encodeURIComponent(kind)}/${encodeURIComponent(data.id)}`)
    } catch {
      setError('Entwurf konnte nicht geöffnet werden. Bitte Belegnummer und Belegart prüfen.')
    } finally { setBusy(false) }
  }}>
    <input aria-label="Belegnummer des Entwurfs" placeholder="Belegnummer" value={number}
      className="rounded border bg-background px-2 py-1" maxLength={80}
      onChange={event => setNumber(event.target.value)} />
    <Button type="submit" variant="outline" disabled={!number.trim() || busy}>Entwurf öffnen</Button>
    {error && <span role="alert">{error}</span>}
  </form>
}
