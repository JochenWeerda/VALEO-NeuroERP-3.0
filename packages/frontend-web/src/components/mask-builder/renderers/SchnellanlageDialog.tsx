import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { apiClient, getAxiosErrorMessage } from '@/lib/api-client'
import type { ScreenFieldDefinition } from '../schema'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

/**
 * Schnellanlage am Suchfeld (Nutzervorgabe 02.12.2026: neue Abladestelle ueber die Stammdatenpflege und zurueck an
 * dieselbe Stelle). Der Server legt den Stammdatensatz an; der neue Eintrag ist danach im Feld gewaehlt.
 */
export function SchnellanlageDialog({ titel, endpunkt, felder, onAngelegt, onAbbrechen }: {
  titel: string
  endpunkt: string
  felder: ScreenFieldDefinition[]
  onAngelegt: (_eintrag: { value: string; label: string }) => void
  onAbbrechen: () => void
}): JSX.Element {
  const [werte, setWerte] = useState<Record<string, string>>({})
  const [speichert, setSpeichert] = useState(false)
  const [fehler, setFehler] = useState<string | null>(null)
  const fehlend = felder.filter(f => f.required && !(werte[f.key] ?? '').trim()).map(f => f.label)

  async function anlegen(): Promise<void> {
    if (speichert || fehlend.length) return
    setSpeichert(true)
    setFehler(null)
    try {
      const nutzdaten = Object.fromEntries(Object.entries(werte).map(([k, v]) => [k, v.trim()]).filter(([, v]) => v))
      const { data } = await apiClient.post<{ value: string; label: string }>(endpunkt, nutzdaten)
      onAngelegt({ value: String(data.value), label: String(data.label ?? data.value) })
    } catch (error) {
      setFehler(getAxiosErrorMessage(error))
    } finally {
      setSpeichert(false)
    }
  }

  return (
    <Dialog open onOpenChange={(offen) => { if (!offen && !speichert) onAbbrechen() }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader><DialogTitle>{titel}</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          {felder.map(feld => <div key={feld.key} className="space-y-1">
            <Label htmlFor={`schnellanlage-${feld.key}`}>{feld.label}{feld.required ? <span className="ml-1 text-destructive">*</span> : null}</Label>
            <Input id={`schnellanlage-${feld.key}`} value={werte[feld.key] ?? ''} disabled={speichert}
              onChange={(event) => { const wert = event.target.value; setWerte(alt => ({ ...alt, [feld.key]: wert })) }} />
          </div>)}
        </div>
        {fehler ? <p role="alert" className="text-sm text-destructive">{fehler}</p> : null}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onAbbrechen} disabled={speichert}>Abbrechen</Button>
          <Button type="button" onClick={() => { void anlegen() }} disabled={speichert || fehlend.length > 0}
            data-testid="schnellanlage-speichern">{speichert ? 'Wird angelegt…' : 'Anlegen und übernehmen'}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
