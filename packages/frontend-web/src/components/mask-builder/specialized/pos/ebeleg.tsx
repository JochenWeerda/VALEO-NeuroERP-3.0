/**
 * E-Beleg an der Kasse (ADR-FIN-CASH-001 BON-02): Der Bon geht nur per Mail hinaus, wenn der Kunde zustimmt
 * (§ 6 Satz 2 KassenSichV). Die Zustimmung wird ausdrücklich angehakt und am Server mit Zeit und Kassierer festgehalten.
 */
import { useState, type FormEvent } from 'react'
import { Mail } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/record-utils'
import { posApi } from './pos-api'

export function EbelegSenden({ bonId, vorbelegt }: { bonId: string; vorbelegt?: string | null }): JSX.Element {
  const [offen, setOffen] = useState(false)
  const [adresse, setAdresse] = useState(vorbelegt ?? '')
  const [zustimmung, setZustimmung] = useState(false)
  const [sendet, setSendet] = useState(false)

  const senden = async (ereignis: FormEvent): Promise<void> => {
    ereignis.preventDefault()
    if (sendet || !zustimmung) return
    setSendet(true)
    try {
      const ergebnis = await posApi.ebeleg(bonId, adresse.trim(), zustimmung)
      toast.success(`E-Beleg an ${ergebnis.empfaenger} gesendet.`)
      setOffen(false)
      setZustimmung(false)
    } catch (fehler) {
      toast.error(`E-Beleg nicht gesendet: ${errorMessage(fehler)}`)
    } finally {
      setSendet(false)
    }
  }

  if (!offen) {
    return (
      <Button type="button" variant="outline" size="touch" onClick={() => setOffen(true)}>
        <Mail className="mr-2 h-5 w-5" aria-hidden />E-Beleg senden</Button>
    )
  }
  return (
    <form className="grid gap-2 rounded-md border p-3" onSubmit={(e) => void senden(e)} aria-label="E-Beleg senden">
      <label className="grid gap-1 text-sm">E-Mail-Adresse des Kunden
        <Input type="email" required value={adresse} onChange={(e) => setAdresse(e.target.value)} autoFocus />
      </label>
      <label className="flex items-center gap-2 text-sm">
        <Checkbox checked={zustimmung} onCheckedChange={(wert) => setZustimmung(wert === true)} />
        Der Kunde stimmt dem elektronischen Beleg zu.
      </label>
      <div className="flex gap-2">
        <Button type="submit" disabled={sendet || !zustimmung || !adresse.trim()}>{sendet ? 'Sendet…' : 'Senden'}</Button>
        <Button type="button" variant="ghost" disabled={sendet} onClick={() => setOffen(false)}>Abbrechen</Button>
      </div>
    </form>
  )
}
