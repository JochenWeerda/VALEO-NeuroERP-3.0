/**
 * Tour aendern (Abnahme LO-03): Fahrzeug, Fahrer, Datum, Notiz und Reihenfolge der offenen Stopps einer geplanten
 * oder laufenden Tour. Gelieferte und stornierte Stopps stehen fest vorn; die Regeln prueft der Server.
 */
import { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp } from 'lucide-react'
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
import { getAxiosErrorMessage } from '@/lib/api-client'
import {
  fetchTourWithDeliveryHints,
  patchLogisticsTour,
  type LogisticsTourDetail,
  type TourStopRow,
} from '@/lib/api/logistics-tours'

const FESTE_STOPPS = new Set(['ABGELIEFERT', 'GELIEFERT', 'STORNIERT'])

type Auswahl = { value: string; label: string }

export function istFesterStopp(stopp: TourStopRow): boolean {
  return FESTE_STOPPS.has(String(stopp.status ?? '').toUpperCase())
}

export function verschiebe(liste: string[], index: number, richtung: -1 | 1): string[] {
  const ziel = index + richtung
  if (ziel < 0 || ziel >= liste.length) return liste
  const neu = [...liste]
  ;[neu[index], neu[ziel]] = [neu[ziel], neu[index]]
  return neu
}

function datumFeld(wert: unknown): string {
  const text = String(wert ?? '')
  return text.length >= 16 ? text.slice(0, 16) : ''
}

function stoppText(stopp: TourStopRow): string {
  return String(stopp.address || stopp.delivery_note_ref || stopp.id || '').trim() || 'Stopp'
}

export function TourAendernDialog({
  tourId,
  fahrzeuge,
  fahrer,
  onClose,
}: {
  tourId: string | null
  fahrzeuge: Auswahl[]
  fahrer: Auswahl[]
  onClose: () => void
}): JSX.Element {
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const [tour, setTour] = useState<LogisticsTourDetail | null>(null)
  const [laden, setLaden] = useState(false)
  const [speichern, setSpeichern] = useState(false)
  const [fahrzeug, setFahrzeug] = useState('')
  const [fahrerId, setFahrerId] = useState('')
  const [datum, setDatum] = useState('')
  const [notiz, setNotiz] = useState('')
  const [reihe, setReihe] = useState<string[]>([])

  useEffect(() => {
    if (!tourId) return
    let aktiv = true
    setLaden(true)
    setTour(null)
    fetchTourWithDeliveryHints(tourId)
      .then((t) => {
        if (!aktiv) return
        setTour(t)
        setFahrzeug(String(t.vehicle_id ?? ''))
        setFahrerId(String(t.driver_id ?? ''))
        setDatum(datumFeld(t.date))
        setNotiz(String(t.notes ?? ''))
        setReihe((t.stops ?? []).filter((s) => !istFesterStopp(s)).map((s) => String(s.id)))
      })
      .catch((e: unknown) => {
        if (!aktiv) return
        toast({ title: 'Tour nicht geladen', description: getAxiosErrorMessage(e), variant: 'destructive' })
        onClose()
      })
      .finally(() => {
        if (aktiv) setLaden(false)
      })
    return () => {
      aktiv = false
    }
  }, [tourId, onClose, toast])

  const stopps = new Map((tour?.stops ?? []).map((s) => [String(s.id), s]))
  const feste = (tour?.stops ?? []).filter(istFesterStopp)

  const handleSpeichern = async (): Promise<void> => {
    if (!tourId || speichern) return
    if (!datum) {
      toast({ title: 'Tourdatum fehlt', variant: 'destructive' })
      return
    }
    setSpeichern(true)
    try {
      await patchLogisticsTour(tourId, {
        date: new Date(datum).toISOString(),
        vehicle_id: fahrzeug || null,
        driver_id: fahrerId || null,
        notes: notiz.trim() || null,
        stopp_reihenfolge: reihe,
      })
      await queryClient.invalidateQueries({ queryKey: ['logistik', 'touren'] })
      toast({ title: 'Tour geändert', description: tourId.slice(0, 8) })
      onClose()
    } catch (e) {
      toast({ title: 'Änderung fehlgeschlagen', description: getAxiosErrorMessage(e), variant: 'destructive' })
    } finally {
      setSpeichern(false)
    }
  }

  return (
    <Dialog open={tourId !== null} onOpenChange={(open) => { if (!open && !speichern) onClose() }}>
      <DialogContent data-testid="tour-aendern-dialog">
        <DialogHeader>
          <DialogTitle>Tour ändern</DialogTitle>
          <DialogDescription>
            Gelieferte und stornierte Stopps bleiben an ihrem Platz; die offenen lassen sich umsortieren.
          </DialogDescription>
        </DialogHeader>
        {laden || !tour ? (
          <p className="text-sm text-muted-foreground">Tour wird geladen …</p>
        ) : (
          <div className="grid gap-3 py-2">
            <div className="grid gap-1">
              <Label htmlFor="tour-aendern-datum">Tourdatum</Label>
              <Input id="tour-aendern-datum" type="datetime-local" value={datum} disabled={speichern}
                onChange={(e) => setDatum(e.target.value)} className="min-h-touch" />
            </div>
            <div className="grid gap-1">
              <Label htmlFor="tour-aendern-fahrzeug">Fahrzeug</Label>
              <NativeSelect id="tour-aendern-fahrzeug" value={fahrzeug} onValueChange={setFahrzeug}
                options={fahrzeuge} placeholder="ohne Fahrzeug" disabled={speichern} />
            </div>
            <div className="grid gap-1">
              <Label htmlFor="tour-aendern-fahrer">Fahrer</Label>
              <NativeSelect id="tour-aendern-fahrer" value={fahrerId} onValueChange={setFahrerId}
                options={fahrer} placeholder="ohne Fahrer" disabled={speichern} />
            </div>
            <div className="grid gap-1">
              <Label htmlFor="tour-aendern-notiz">Notiz</Label>
              <Input id="tour-aendern-notiz" value={notiz} disabled={speichern}
                onChange={(e) => setNotiz(e.target.value)} className="min-h-touch" />
            </div>
            <div className="grid gap-1">
              <span className="text-2xs uppercase tracking-wide text-muted-foreground">Stoppreihenfolge</span>
              <ol className="space-y-1 text-sm">
                {feste.map((s) => (
                  <li key={String(s.id)} className="text-muted-foreground">{stoppText(s)} ({String(s.status)})</li>
                ))}
                {reihe.map((id, index) => (
                  <li key={id} className="flex items-center gap-2">
                    <span className="flex-1">{stoppText(stopps.get(id) ?? { id })}</span>
                    <Button type="button" variant="ghost" size="icon" aria-label="Stopp nach oben"
                      disabled={speichern || index === 0} onClick={() => setReihe((r) => verschiebe(r, index, -1))}>
                      <ArrowUp className="h-4 w-4" />
                    </Button>
                    <Button type="button" variant="ghost" size="icon" aria-label="Stopp nach unten"
                      disabled={speichern || index === reihe.length - 1}
                      onClick={() => setReihe((r) => verschiebe(r, index, 1))}>
                      <ArrowDown className="h-4 w-4" />
                    </Button>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
        <DialogFooter>
          <Button type="button" variant="ghost" disabled={speichern} onClick={onClose}>Abbrechen</Button>
          <Button type="button" disabled={speichern || laden || !tour} onClick={() => void handleSpeichern()}>
            {speichern ? 'Wird gespeichert …' : 'Speichern'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
