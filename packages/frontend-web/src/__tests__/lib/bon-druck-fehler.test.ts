/** ADR-FIN-CASH-001 BON-04: Druck- und Übertragungsfehler bleiben am Gerät; sie buchen nichts und ändern den Bon nicht. */
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BonBeleg } from '@/components/mask-builder/specialized/pos/pos-api'
import { BonDrucker, bonBytes, bonZeilen } from '@/lib/services/bon-druck'

const beleg = {
  verkaeufer: { name: 'Synthetik Landhandel', strasse: 'Hofweg 1', plz: '26000', ort: 'Probedorf', ust_id: null, steuernummer: 'SYN-1' },
  art: 'verkauf', nummer: 'POS-1', kunde: null, original_nummer: null, grund: null, positionen: [], gesamt: '9.98',
  zahlungen: [{ art: 'bar', betrag: '9.98' }], gegeben: null, rueckgeld: null, steuern: [],
  tse: {
    zustand: 'FINISHED', transaktion: 't', transaktionsnummer: '17', kasse: 'K1', seriennummer: 'S', signatur: 'SIG',
    signaturzaehler: 42, qr_code: null, beginn: '2026-12-22T10:00:00Z', ende: '2026-12-22T10:00:03Z',
    simuliert: false, umgebung: 'LIVE', ausfall: false,
  },
} as unknown as BonBeleg

const verbunden = (drucker: BonDrucker, sende: (_d: Uint8Array) => Promise<unknown>) => {
  ;(drucker as unknown as { sende: typeof sende }).sende = sende
}

afterEach(() => { vi.restoreAllMocks() })

describe('Druck- und Übertragungsfehler', () => {
  it('ein abgebrochener Druck meldet den Fehler, trennt das Gerät und ruft den Server nicht', async () => {
    const netz = vi.spyOn(globalThis, 'fetch')
    const drucker = new BonDrucker()
    verbunden(drucker, vi.fn().mockRejectedValue(new Error('Papier leer')))
    await expect(drucker.drucken(beleg)).rejects.toThrow('Papier leer')
    expect(drucker.verbunden).toBe(false) // der nächste Versuch geht über den Browserdruck
    expect(netz).not.toHaveBeenCalled()
  })

  it('der Nachdruck nach dem Fehler sendet denselben Bon mit Vermerk, sonst unverändert', async () => {
    const drucker = new BonDrucker()
    const sende = vi.fn().mockResolvedValue(undefined)
    verbunden(drucker, sende)
    await drucker.drucken(beleg, { nachdruck: true })
    expect(Array.from(sende.mock.calls[0][0] as Uint8Array)).toEqual(Array.from(bonBytes(beleg, { nachdruck: true })))
    const erst = bonZeilen(beleg).map((z) => z.links)
    const nach = bonZeilen(beleg, { nachdruck: true }).map((z) => z.links)
    expect(nach.filter((z) => !erst.includes(z)).join(' ')).toMatch(/NACHDRUCK/i)
    expect(erst.filter((z) => !nach.includes(z))).toEqual([]) // Signatur, Summen, Nummer bleiben
  })
})
