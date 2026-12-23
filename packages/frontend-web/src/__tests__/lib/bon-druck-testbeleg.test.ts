/** ADR-FIN-CASH-001: Belege aus Mock- und Sandbox-TSE tragen sichtbar den Vermerk TESTBELEG. */
import { describe, expect, it } from 'vitest'
import type { BonBeleg } from '@/components/mask-builder/specialized/pos/pos-api'
import { bonZeilen } from '@/lib/services/bon-druck'

const beleg = (tse: Record<string, unknown> | null): BonBeleg => ({
  verkaeufer: { name: 'Synthetik Landhandel', strasse: null, plz: null, ort: null, ust_id: null, steuernummer: null },
  art: 'verkauf', nummer: 'POS-1', kunde: null, original_nummer: null, grund: null, positionen: [], gesamt: '1.00',
  zahlungen: [], gegeben: null, rueckgeld: null, steuern: [],
  tse: tse && {
    zustand: 'FINISHED', transaktion: 't', transaktionsnummer: '17', kasse: 'K1', seriennummer: 'S', signatur: 'SIG',
    signaturzaehler: 42, qr_code: null, beginn: '2026-12-22T10:00:00Z', ende: '2026-12-22T10:00:03Z', ausfall: false, ...tse,
  },
}) as unknown as BonBeleg

const texte = (tse: Record<string, unknown> | null) => bonZeilen(beleg(tse)).map((z) => z.links)

describe('Testbelege', () => {
  it('Sandbox-TSE (fiskaly TEST) ist ein Testbeleg', () => {
    const zeilen = texte({ simuliert: true, umgebung: 'TEST' })
    expect(zeilen).toContain('TESTBELEG')
    expect(zeilen).toContain('TESTBETRIEB - Sandbox-TSE, kein Kassenbeleg')
  })

  it('Mock-TSE ist ein Testbeleg', () => {
    const zeilen = texte({ simuliert: true, umgebung: 'MOCK' })
    expect(zeilen).toContain('TESTBELEG')
    expect(zeilen).toContain('TESTBETRIEB - simulierte TSE, kein Kassenbeleg')
  })

  it('LIVE-TSE druckt keinen Testvermerk', () => {
    const zeilen = texte({ simuliert: false, umgebung: 'LIVE' })
    expect(zeilen.some((z) => z.includes('TESTBELEG') || z.includes('TESTBETRIEB'))).toBe(false)
  })
})
