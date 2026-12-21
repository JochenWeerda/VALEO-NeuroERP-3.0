import { resolveScrollPolicy } from '@/components/mask-builder/scroll-policy'
import { describe, expect, it } from 'vitest'
import type { ScreenDefinition, ScreenFieldDefinition } from '@/components/mask-builder/schema'
import { compileRenderPlanFromScreenDefinition as compile } from '@/components/mask-builder/render-plan/schema-compiler'
import { suggestField, suggestLayout } from '@/components/mask-builder/render-plan/layout-optimizer'

const screen: ScreenDefinition = {
  id: 'test/semantic-layout', schemaVersion: 1, title: 'Rechnung', domain: 'inventory', mode: 'detail',
  fields: [{ key: 'beleg_nr', label: 'Nummer', type: 'text', required: true }],
  tabs: [{ key: 'info', label: 'Info', fields: [{ key: 'unit', label: 'ME', type: 'text' }] }],
  tables: [{ key: 'lines', label: 'Positionen', columns: [{ key: 'sku', label: 'Artikel' }] }],
  actions: [{ key: 'save', label: 'Speichern', kind: 'primary', permission: 'write', zone: 'commit' },
    { key: 'back', label: 'Zurück' }],
}
const enabled = { featureFlags: { semanticLayout: true } }
describe('semantic layout', () => {
  it.each([
    ['unit', 'micro', 'quantity'], ['rabatt_prozent', 'xs', 'price'], ['unitPrice', 'sm', 'price'],
    ['beleg_nr', 'md', 'document'], ['matchcode', 'lg', 'partner'], ['artikelbezeichnung', 'xl', 'article'],
    ['shippingAddress', 'wide', 'address'], ['payment_terms', 'adaptive', 'payment'],
    ['incoterms', 'adaptive', 'delivery'], ['taxRate', 'xs', 'tax'], ['net_total', 'adaptive', 'totals'],
    ['status', 'adaptive', 'status'], ['community', 'adaptive', undefined],
  ])('classifies %s', (key, fieldSize, group) => {
    expect(suggestField({ key: String(key), label: 'x', type: 'text' })).toEqual({ fieldSize, group })
  })
  const cases: [Partial<ScreenFieldDefinition>, string][] = [
    [{ type: 'textarea' }, 'full'], [{ type: 'table' }, 'full'], [{ type: 'lookup' }, 'lg'],
    [{ lookupEndpoint: '/lookup' }, 'lg'], [{ format: 'iban' }, 'xl'], [{ type: 'date' }, 'sm'],
    [{ type: 'percentage' }, 'xs'], [{ type: 'number' }, 'sm'], [{ unit: 'kg' }, 'sm'],
    [{ unitField: 'me' }, 'md'], [{ type: 'datetime' }, 'md'], [{ renderHint: 'multiLine' }, 'full'],
  ]
  it.each(cases)('uses metadata %o', (metadata, size) => {
    expect(suggestField({ key: 'x', label: 'X', type: 'text', ...metadata }).fieldSize).toBe(size)
  })
  it('respects explicit sizes and long numbers and ignores invalid bounds', () => {
    const field = { key: 'beleg_nr', type: 'text', label: 'Nr' } as const
    expect(suggestField({ ...field, fieldSize: 'xs' }, 120).fieldSize).toBe('xs')
    const longNumber = { ...field, maxLength: 60 }
    expect(suggestField(longNumber).fieldSize).toBe('wide')
    expect(suggestField(field, 3).fieldSize).toBe('md')
    expect(suggestField(field, 81).fieldSize).toBe('full')
    expect(suggestField(field, -2).fieldSize).toBe('md')
  })
  it('isolates cached variants, tab fields and validation metadata without mutating input', () => {
    const original = JSON.stringify(screen)
    const baseline = compile(screen)
    const optimized = compile(screen, enabled)
    expect(optimized.fieldsByKey.beleg_nr).toMatchObject({ group: 'document', fieldSize: 'md', required: true })
    expect(suggestLayout(optimized, 1200, 400, {}).fields).toMatchObject([
      { key: 'beleg_nr', region: 'header' }, { key: 'unit', region: 'details', tab: 'info' },
    ])
    expect(optimized.fieldsByTab.info[0].fieldSize).toBe('micro')
    expect(compile(screen, enabled)).toBe(optimized)
    const longer = compile({ ...screen, agentContract: { validationRules: [
      { fieldKey: 'beleg_nr', rule: 'maxLength:40', severity: 'blocking' },
      { fieldKey: 'beleg_nr', rule: 'required', severity: 'blocking' },
    ] } }, enabled)
    expect(longer.fieldsByKey.beleg_nr.fieldSize).toBe('xl')
    expect(compile(screen)).toBe(baseline)
    expect(baseline.fieldsByKey.beleg_nr.fieldSize).toBeUndefined()
    expect(baseline.fieldsByKey.beleg_nr).not.toHaveProperty('group')
    expect(JSON.stringify(screen)).toBe(original)
  })
  it.each([1, 5, 12, 150])('sizes %i rows only within the chosen scroll owner', count => {
    const plan = compile(screen, enabled)
    const layout = (width: number, height: number) => suggestLayout(plan, width, height, { lines: count })
    expect(layout(1280, 400)).toMatchObject({ owner: 'table', columns: 3, tables: [{ height: Math.min(400, count * 44) }] })
    expect(layout(900, 159)).toMatchObject({ owner: 'page', columns: 2, tables: [{ height: count * 44 }] })
    expect(layout(390, 400)).toMatchObject({ owner: 'page', columns: 1, tables: [{ height: count * 44 }] })
  })
  it('keeps roles, zones, density and explicit page policy', () => {
    const reader = suggestLayout(compile(screen), 1280, 500, {})
    expect(reader.actions).toEqual([{ key: 'back', priority: 'secondary', zone: 'header' }])
    expect(reader.tables[0].height).toBeUndefined()
    const plan = compile({ ...screen, layout: { density: 'expertDense', scrollPolicy: { ...resolveScrollPolicy(screen), verticalOwner: 'page', ownerKey: undefined } } },
      { ...enabled, permissions: ['write'] })
    expect(suggestLayout(plan, 1280, 500, { lines: 150 })).toMatchObject({
      density: 'expertDense', owner: 'page', tables: [{ height: 5400 }],
      actions: [{ priority: 'primary', zone: 'commit' }, ...reader.actions],
    })
  })
})
