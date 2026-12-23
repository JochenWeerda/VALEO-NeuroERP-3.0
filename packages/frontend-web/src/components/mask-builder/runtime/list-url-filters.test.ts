import { describe, expect, it } from 'vitest'
import { applyClientTableQuery } from './client-table-query'
import { urlFilterPlan } from './list-url-filters'
import { validateScreenDefinition, type ListExperience, type ScreenDefinition } from '../schema'

const filters: ListExperience['urlFilters'] = [{ param: 'kunde', field: 'kunde_id', label: 'Kunde', labelParam: 'kunde_name' }]
const rows = [
  { rechnungsnr: 'RE-1', kunde_id: 'cust-1', kunde_name: 'Müller' },
  { rechnungsnr: 'RE-2', kunde_id: 'cust-10', kunde_name: 'Meyer' },
  { rechnungsnr: 'RE-3', kunde_id: 'cust-1', kunde_name: 'Müller' },
]

describe('Filter aus der Adresszeile', () => {
  it('filtert exakt auf die Kunden-ID und beschriftet den Chip mit dem Namen', () => {
    const plan = urlFilterPlan(filters, new URLSearchParams('kunde=cust-1&kunde_name=M%C3%BCller'), undefined)
    expect(plan).toEqual({ kunde_id: { op: 'eq', value: 'cust-1', label: 'Müller', fieldLabel: 'Kunde' } })
    // cust-10 enthaelt cust-1: nur ein exakter Vergleich trennt die Kunden.
    expect(applyClientTableQuery(rows, { page: 1, pageSize: 25, filterPlan: plan }).filteredRows.map(r => r.rechnungsnr)).toEqual(['RE-1', 'RE-3'])
  })

  it('ignoriert nicht deklarierte Parameter und behaelt fremde Filter', () => {
    const vorher = { waehrung: { op: 'eq' as const, value: 'EUR' } }
    expect(urlFilterPlan(filters, new URLSearchParams('konto_nr=1&kunde_name=X'), vorher)).toEqual(vorher)
    expect(urlFilterPlan(filters, new URLSearchParams(''), undefined)).toBeUndefined()
    expect(urlFilterPlan(undefined, new URLSearchParams('kunde=cust-1'), vorher)).toBe(vorher)
  })

  it('ohne Namen zeigt der Chip die Kennung', () => {
    expect(urlFilterPlan(filters, new URLSearchParams('kunde=cust-1'), undefined)?.kunde_id?.label).toBe('cust-1')
  })
})

describe('Vertrag der URL-Filter', () => {
  const screen = { schemaVersion: 1, id: 'finance/op-debitoren', domain: 'finance', mode: 'list', title: 'OP',
    tables: [{ key: 'list', label: 'OP', columns: [{ key: 'rechnungsnr', label: 'Beleg' }] }] } as ScreenDefinition
  const experience: ListExperience = { searchFields: ['rechnungsnr'], aggregates: [], urlFilters: filters,
    export: { filenamePrefix: 'op', delimiter: ';', columns: [{ key: 'rechnungsnr', label: 'Beleg' }] } }

  it('nimmt einen deklarierten Filter an, das Feld muss keine Spalte sein', () => {
    expect(validateScreenDefinition({ ...screen, listExperience: experience })).not.toContain('listExperience is invalid')
  })

  it('lehnt doppelte Parameter, fremde Schluessel und reservierte Namen ab', () => {
    for (const bad of [
      [...filters!, { param: 'kunde', field: 'konto_nr', label: 'Konto' }],
      [{ ...filters![0], labelParam: 'kunde' }],
      [{ ...filters![0], op: 'contains' }],
      [{ ...filters![0], field: '__proto__' }],
      Array.from({ length: 5 }, (_, i) => ({ param: `p${i}`, field: `f${i}`, label: 'X' })),
    ]) expect(validateScreenDefinition({ ...screen, listExperience: { ...experience, urlFilters: bad } } as ScreenDefinition)).toContain('listExperience is invalid')
  })
})
