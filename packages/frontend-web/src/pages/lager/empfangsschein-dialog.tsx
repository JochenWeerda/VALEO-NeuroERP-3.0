/**
 * Empfangsschein der Fremdeinlagerung erfassen (Abnahme LG-06): Eigentuemer, Lagerhalle, Artikel, Menge, Charge.
 *
 * Lager, Eigentuemer (Kundennummer) und Artikel (Artikelnummer) loest der Server im eigenen Mandanten auf; ohne
 * Nummer vergibt er ES-<Datum>-<laufend>. Doppelte Nummer = 409, unbekannte Stammdaten = 422.
 */
import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { useToast } from '@/hooks/use-toast'
import { apiClient, getAxiosErrorMessage } from '@/lib/api-client'
import { useWarehouses } from '@/lib/api/inventory'

type Formular = {
  einlagerungs_nr: string
  eigentuemer_id: string
  eigentuemer_name: string
  warehouse_id: string
  lagerort: string
  artikel_nr: string
  charge: string
  menge_eingelagert: string
  einlagerungsdatum: string
  geplante_auslagerung: string
  notiz: string
}

const LEER: Formular = {
  einlagerungs_nr: '', eigentuemer_id: '', eigentuemer_name: '', warehouse_id: '', lagerort: '', artikel_nr: '',
  charge: '', menge_eingelagert: '', einlagerungsdatum: new Date().toISOString().slice(0, 10),
  geplante_auslagerung: '', notiz: '',
}

/** Nutzdaten fuer POST /einkauf/fremdwaren-einlagerung; ``string`` = Grund, warum noch nicht gespeichert wird. */
export function empfangsscheinRumpf(f: Formular): Record<string, unknown> | string {
  if (!f.eigentuemer_id.trim()) return 'Eigentümer fehlt'
  if (!f.warehouse_id) return 'Lagerhalle fehlt'
  const menge = Number(f.menge_eingelagert.replace(',', '.'))
  if (!Number.isFinite(menge) || menge <= 0) return 'Menge muss größer als 0 sein'
  const optional = (wert: string): string | null => wert.trim() || null
  return {
    einlagerungs_nr: optional(f.einlagerungs_nr),
    eigentuemer_id: f.eigentuemer_id.trim(),
    eigentuemer_name: optional(f.eigentuemer_name),
    warehouse_id: f.warehouse_id,
    lagerort: optional(f.lagerort),
    artikel_nr: optional(f.artikel_nr),
    charge: optional(f.charge),
    menge_eingelagert: menge,
    einlagerungsdatum: f.einlagerungsdatum || null,
    geplante_auslagerung: f.geplante_auslagerung || null,
    notiz: optional(f.notiz),
  }
}

const FELDER: Array<{ key: keyof Formular; label: string; type?: string }> = [
  { key: 'eigentuemer_id', label: 'Eigentümer (Kundennummer)' },
  { key: 'eigentuemer_name', label: 'Name (nur ohne Kundenstamm)' },
  { key: 'artikel_nr', label: 'Artikelnummer' },
  { key: 'charge', label: 'Charge' },
  { key: 'menge_eingelagert', label: 'Menge', type: 'number' },
  { key: 'lagerort', label: 'Lagerort / Box' },
  { key: 'einlagerungsdatum', label: 'Einlagerungsdatum', type: 'date' },
  { key: 'geplante_auslagerung', label: 'Geplante Auslagerung', type: 'date' },
  { key: 'einlagerungs_nr', label: 'Empfangsschein-Nr. (leer = fortlaufend)' },
  { key: 'notiz', label: 'Notiz' },
]

export function EmpfangsscheinDialog({ open, screenId, onClose }: {
  open: boolean
  screenId: string
  onClose: () => void
}): JSX.Element {
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const lager = useWarehouses({ is_active: true })
  const [formular, setFormular] = useState<Formular>(LEER)
  const [speichern, setSpeichern] = useState(false)
  const lagerOptionen = (lager.data?.items ?? []).map((l) => ({ value: String(l.id), label: String(l.name ?? l.id) }))
  const setze = (key: keyof Formular, wert: string): void => setFormular((f) => ({ ...f, [key]: wert }))

  const handleSpeichern = async (): Promise<void> => {
    if (speichern) return
    const rumpf = empfangsscheinRumpf(formular)
    if (typeof rumpf === 'string') {
      toast({ title: rumpf, variant: 'destructive' })
      return
    }
    setSpeichern(true)
    try {
      const antwort = await apiClient.post<{ id: string; einlagerungs_nr: string }>(
        '/api/v1/einkauf/fremdwaren-einlagerung', rumpf)
      await queryClient.invalidateQueries({ queryKey: [screenId] })
      toast({ title: 'Empfangsschein erfasst', description: antwort.data.einlagerungs_nr })
      setFormular(LEER)
      onClose()
    } catch (e) {
      toast({ title: 'Empfangsschein nicht gespeichert', description: getAxiosErrorMessage(e), variant: 'destructive' })
    } finally {
      setSpeichern(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={(offen) => { if (!offen && !speichern) onClose() }}>
      <DialogContent data-testid="empfangsschein-dialog">
        <DialogHeader>
          <DialogTitle>Empfangsschein erfassen</DialogTitle>
          <DialogDescription>Fremde Ware einlagern: Eigentümer, Lagerhalle, Artikel und Menge.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 py-2 sm:grid-cols-2">
          <div className="grid gap-1 sm:col-span-2">
            <Label htmlFor="empfangsschein-lager">Lagerhalle</Label>
            <NativeSelect id="empfangsschein-lager" value={formular.warehouse_id} options={lagerOptionen}
              onValueChange={(wert) => setze('warehouse_id', wert)} placeholder="Lagerhalle wählen" disabled={speichern} />
          </div>
          {FELDER.map((feld) => (
            <div key={feld.key} className="grid gap-1">
              <Label htmlFor={`empfangsschein-${feld.key}`}>{feld.label}</Label>
              <Input id={`empfangsschein-${feld.key}`} type={feld.type ?? 'text'} value={formular[feld.key]}
                disabled={speichern} onChange={(e) => setze(feld.key, e.target.value)} className="min-h-touch" />
            </div>
          ))}
        </div>
        <DialogFooter>
          <Button type="button" variant="ghost" disabled={speichern} onClick={onClose}>Abbrechen</Button>
          <Button type="button" disabled={speichern} onClick={() => void handleSpeichern()}>
            {speichern ? 'Wird gespeichert …' : 'Empfangsschein speichern'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
