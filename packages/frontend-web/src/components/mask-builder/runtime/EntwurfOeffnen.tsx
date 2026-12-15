import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { apiClient } from '@/lib/api-client'
import { useNavigate } from '@/app/routing/typed-router'

/** Wie in L3: Belegnummer eingeben, gespeicherten Entwurf derselben Belegart oeffnen. */
export function EntwurfOeffnen({ belegart, detailRoute }: { belegart: string; detailRoute: string }): JSX.Element {
  const navigate = useNavigate()
  const [nummer, setNummer] = useState('')
  const [fehler, setFehler] = useState('')
  const [suche, setSuche] = useState(false)
  return (
    <form className="inline-flex items-center gap-2" aria-label="Entwurf öffnen" onSubmit={async event => {
      event.preventDefault()
      const eingabe = nummer.trim()
      if (suche || !eingabe) return
      setSuche(true)
      setFehler('')
      try {
        const { data } = await apiClient.get<{ id: string }>(
          `/api/v1/belege/${encodeURIComponent(belegart)}/entwurf`, { params: { nummer: eingabe } })
        if (!data?.id) throw new Error('Entwurf fehlt')
        navigate(detailRoute.replace('{entity_id}', encodeURIComponent(data.id)))
      } catch {
        setFehler(`Kein Entwurf mit der Nummer ${eingabe}.`)
      } finally {
        setSuche(false)
      }
    }}>
      <Input aria-label="Belegnummer des Entwurfs" placeholder="Beleg-Nr." value={nummer} maxLength={60}
        className="h-9 w-44" onChange={event => setNummer(event.target.value)} />
      <Button type="submit" variant="outline" disabled={suche || !nummer.trim()}>Entwurf öffnen</Button>
      {fehler && <span role="alert" className="text-sm text-status-error">{fehler}</span>}
    </form>
  )
}
