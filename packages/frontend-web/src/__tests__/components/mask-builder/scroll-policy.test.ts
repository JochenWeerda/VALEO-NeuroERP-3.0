import { expect, it } from 'vitest'
import { validateScreenDefinition, type ScreenDefinition } from '@/components/mask-builder/schema'
import { resolveScrollPolicy } from '@/components/mask-builder/scroll-policy'
import { compileRenderPlanFromScreenDefinition } from '@/components/mask-builder/render-plan/schema-compiler'
import { renderPlanToScreenDefinition } from '@/components/mask-builder/render-plan/plan-to-screen'

const screen: ScreenDefinition = {
  schemaVersion: 1, id: 'finance/ar-open-item', title: 'Offene Posten', domain: 'finance', mode: 'list',
  tables: [{ key: 'items', label: 'Posten', columns: [{ key: 'nr', label: 'Nr' }] }],
}

it('compiles legacy list masks and retains an explicit owner across a plan round trip', () => {
  const plan = compileRenderPlanFromScreenDefinition(screen)
  expect(plan.shell.scrollPolicy).toMatchObject({ verticalOwner: 'table', ownerKey: 'items' })
  expect(renderPlanToScreenDefinition(plan).layout?.scrollPolicy).toEqual(plan.shell.scrollPolicy)
  const custom = resolveScrollPolicy({ ...screen, mode: 'cockpit' })
  const other = compileRenderPlanFromScreenDefinition({ ...screen, layout: { scrollPolicy: custom } })
  expect(other.shell.scrollPolicy?.verticalOwner).toBe('page')
  expect(other.cacheKey).not.toBe(plan.cacheKey)
})

it('assigns mobile, master data and report views', () => {
  expect(resolveScrollPolicy({ ...screen, layout: { preferredMode: 'mobileStack' } }).verticalOwner).toBe('page')
  expect(resolveScrollPolicy({ ...screen, mode: 'detail', tabs: [
    { key: 'a', label: 'A' }, { key: 'b', label: 'B' },
  ] }).verticalOwner).toBe('activeTab')
  expect(resolveScrollPolicy({ ...screen, layout: { floorplan: 'analyticalList' } }).verticalOwner).toBe('content')
})

it.each([{ ownerKey: 'missing' }, { preventNestedScroll: false }, { fallback: 'table' }, { horizontalScroll: 'page' }])(
  'rejects invalid policies %j', invalid => {
    const scrollPolicy = { ...resolveScrollPolicy(screen), ...invalid }
    expect(validateScreenDefinition({ ...screen, layout: { scrollPolicy } } as ScreenDefinition))
      .toContain('layout.scrollPolicy is invalid')
  },
)

it('names the unknown table when the owner does not exist', () => {
  const scrollPolicy = { ...resolveScrollPolicy(screen), ownerKey: 'missing' }
  expect(() => resolveScrollPolicy({ ...screen, layout: { scrollPolicy } })).toThrow('Unbekannte Scrolltabelle: missing')
})
