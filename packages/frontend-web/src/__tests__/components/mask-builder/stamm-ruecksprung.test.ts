import { beforeEach, describe, expect, it } from 'vitest'
import {
  absprungZiel, anlageLabel, holeEntwurf, istInternerPfad, leseUebernahme, merkeEntwurf, ruecksprungZiel,
} from '@/components/mask-builder/runtime/stamm-ruecksprung'

beforeEach(() => window.sessionStorage.clear())

describe('Neuanlage mit Ruecksprung', () => {
  it('nimmt nur interne Pfade an', () => {
    expect(istInternerPfad('/belege/sales_offer/neu')).toBe(true)
    for (const pfad of ['https://x.example', '//x.example', '/a\\b', 'belege', '/a\nb', '', null]) {
      expect(istInternerPfad(pfad)).toBe(false)
    }
  })

  it('baut den Absprung ohne fruehere Uebernahme-Parameter', () => {
    expect(absprungZiel('/crm/kunden/neu', '/belege/sales_offer/neu?tab=kopf&uebernahme=customer_id&uebernahmeId=1',
      'customer_id')).toBe('/crm/kunden/neu?zurueck=%2Fbelege%2Fsales_offer%2Fneu%3Ftab%3Dkopf&zurueckFeld=customer_id')
  })

  it('kehrt nur mit gueltigem Ziel und Feld zurueck', () => {
    const suche = new URLSearchParams({ zurueck: '/belege/sales_offer/neu?tab=kopf', zurueckFeld: 'customer_id' })
    expect(ruecksprungZiel(suche, 'cu-1', 'Müller KG · 100')).toBe(
      '/belege/sales_offer/neu?tab=kopf&uebernahme=customer_id&uebernahmeId=cu-1&uebernahmeLabel=M%C3%BCller+KG+%C2%B7+100')
    expect(ruecksprungZiel(new URLSearchParams({ zurueck: '//boese', zurueckFeld: 'x' }), '1', 'a')).toBeNull()
    expect(ruecksprungZiel(new URLSearchParams({ zurueck: '/a', zurueckFeld: 'x y' }), '1', 'a')).toBeNull()
    expect(ruecksprungZiel(new URLSearchParams(), '1', 'a')).toBeNull()
  })

  it('liest die Uebernahme und faellt beim Label auf die ID zurueck', () => {
    expect(leseUebernahme(new URLSearchParams({ uebernahme: 'customer_id', uebernahmeId: 'cu-1' })))
      .toEqual({ feld: 'customer_id', id: 'cu-1', label: 'cu-1' })
    expect(leseUebernahme(new URLSearchParams({ uebernahme: 'customer_id' }))).toBeNull()
  })

  it('merkt den Entwurf einmalig', () => {
    merkeEntwurf('beleg/sales-offer', { doc_number: 'E1' })
    expect(holeEntwurf('beleg/sales-offer')).toEqual({ doc_number: 'E1' })
    expect(holeEntwurf('beleg/sales-offer')).toEqual({})
    window.sessionStorage.setItem('valeo:beleg-entwurf:x', '{kaputt')
    expect(holeEntwurf('x')).toEqual({})
  })

  it('bezeichnet die Anlage wie die Belegsuche', () => {
    expect(anlageLabel({ company_name: 'Müller KG', customer_number: '10042' }, { suchbegriff: 'Müller Hof' }))
      .toBe('Müller Hof · 10042 · Müller KG')
    expect(anlageLabel({ id: 'x', firmenname: 'Agrar Nord eG', lieferantennummer: 'L-7' }, {})).toBe('L-7 · Agrar Nord eG')
  })
})
