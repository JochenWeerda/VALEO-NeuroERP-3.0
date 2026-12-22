/**
 * Gutschein verkaufen (ADR kasse-neuaufbau-20261221, K6a). Der Verkauf ist ein eigener TSE-Vorgang; eingeloest wird
 * ein Gutschein beim Bezahlen eines Bons (BezahlDialog). Die Vorgangskennung bleibt im Dialog gleich: Ein zweiter
 * Versuch nach einer Stoerung setzt denselben Verkauf fort, statt einen zweiten Gutschein auszugeben.
 */
import { useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Printer } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { bonDrucker } from '@/lib/services/bon-druck'
import { errorMessage } from '@/lib/record-utils'
import { Feld } from './dialoge'
import { ausCent, cent, eingabe, euro, posApi, type GutscheinDruck } from './pos-api'

const WERTE = [1000, 2000, 2500, 5000]
const HOECHST = 1_000_000

export function GutscheinVerkaufDialog({ zu }: { zu: () => void }): JSX.Element {
  const queryClient = useQueryClient()
  const vorgang = useRef(crypto.randomUUID())
  const [wert, setWert] = useState('')
  const [zahlart, setZahlart] = useState<'bar' | 'karte'>('bar')
  const [bestaetigt, setBestaetigt] = useState(false)
  const [laeuft, setLaeuft] = useState(false)
  const [druckt, setDruckt] = useState(false)
  const [verkauft, setVerkauft] = useState<GutscheinDruck | null>(null)

  const betrag = eingabe(wert, 2)
  const wertCent = betrag === null ? 0 : cent(betrag)
  const wertGueltig = wertCent > 0 && wertCent <= HOECHST
  const gueltig = wertGueltig && (zahlart === 'bar' || bestaetigt)

  /** Nur die Arbeit: Den Wartestand haelt, wer aufruft (Verkauf oder Nachdruck). */
  const drucken = async (gutschein: GutscheinDruck, nachdruck = false): Promise<void> => {
    try {
      await bonDrucker.druckeGutschein(gutschein, { nachdruck })
    } catch (fehler) {
      toast.error(`Der Gutschein wurde nicht gedruckt: ${errorMessage(fehler)}`)
    }
  }

  const nachdrucken = async (gutschein: GutscheinDruck): Promise<void> => {
    if (druckt) return
    setDruckt(true)
    try {
      await drucken(gutschein, true)
    } finally {
      setDruckt(false)
    }
  }

  const verkaufen = async (): Promise<void> => {
    if (!gueltig || laeuft) return
    setLaeuft(true)
    try {
      const gutschein = await posApi.gutscheinVerkaufen({ wert: ausCent(wertCent), zahlart, vorgang: vorgang.current })
      setVerkauft(gutschein)
      toast.success(`Gutschein ${gutschein.code} über ${euro(gutschein.wert)} verkauft.`)
      void queryClient.invalidateQueries({ queryKey: ['pos', 'kassentag'] })
      await drucken(gutschein)
    } catch (fehler) {
      toast.error(errorMessage(fehler, 'Der Gutschein wurde nicht verkauft.'))
    } finally {
      setLaeuft(false)
    }
  }

  return (
    <Dialog open onOpenChange={(offen) => { if (!offen && !laeuft) zu() }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Gutschein verkaufen</DialogTitle>
          <DialogDescription>
            Ein Wertgutschein für alle Waren. Er ist beim Verkauf nicht steuerbar und gilt bis Ende des dritten Jahres.
          </DialogDescription>
        </DialogHeader>
        {verkauft ? (
          <div className="space-y-3" aria-live="polite">
            <p className="text-center font-mono text-2xl tracking-wider">{verkauft.code}</p>
            <p className="flex justify-between"><span>Wert</span><span className="tabular-nums">{euro(verkauft.wert)}</span></p>
            <p className="flex justify-between"><span>Gültig bis</span>
              <span>{new Date(`${verkauft.gueltig_bis}T12:00:00`).toLocaleDateString('de-DE')}</span></p>
            {verkauft.tse?.ausfall ? <p className="text-sm text-status-warning">TSE ausgefallen: Verkauf ohne Signatur festgehalten.</p> : null}
            <DialogFooter className="gap-2">
              <Button type="button" variant="outline" disabled={druckt} onClick={() => void nachdrucken(verkauft)}>
                <Printer className="mr-2 h-4 w-4" aria-hidden />{druckt ? 'Druckt…' : 'Nachdrucken'}</Button>
              <Button type="button" onClick={zu}>Fertig</Button>
            </DialogFooter>
          </div>
        ) : (
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void verkaufen() }}>
            <Feld id="pos-gutschein-wert" titel="Wert in Euro"
              hinweis={wert !== '' && !wertGueltig ? 'Mehr als 0 € und höchstens 10.000 €.' : undefined}>
              <Input id="pos-gutschein-wert" inputMode="decimal" autoFocus value={wert} onChange={(e) => setWert(e.target.value)} />
            </Feld>
            <div role="group" aria-label="Schnellwahl Gutscheinwert" className="flex flex-wrap gap-2">
              {WERTE.map((w) => (
                <Button key={w} type="button" variant="outline" size="touch" onClick={() => setWert(ausCent(w).replace('.', ','))}>
                  {euro(ausCent(w))}</Button>
              ))}
            </div>
            <div role="group" aria-label="Zahlart" className="grid grid-cols-2 gap-2">
              {([['bar', 'Bar'], ['karte', 'Karte']] as const).map(([art, titel]) => (
                <Button key={art} type="button" size="touch" variant={zahlart === art ? 'default' : 'outline'} aria-pressed={zahlart === art}
                  onClick={() => { setZahlart(art); setBestaetigt(false) }}>{titel}</Button>
              ))}
            </div>
            {zahlart === 'karte' ? (
              <Label className="flex min-h-touch items-center gap-3">
                <Checkbox checked={bestaetigt} onCheckedChange={(ja) => setBestaetigt(ja === true)} />
                Das Kartenterminal hat {euro(ausCent(wertCent))} bestätigt
              </Label>
            ) : null}
            <DialogFooter>
              <Button type="submit" size="touch-xl" className="w-full" disabled={!gueltig || laeuft}>
                {laeuft ? 'Wird gebucht…' : `Gutschein über ${euro(ausCent(wertCent))} verkaufen`}</Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}
