import { describe, expect, it } from 'vitest'
import { resolveNavigationRoute } from '@/components/mask-builder/runtime/navigation-route'

describe('resolveNavigationRoute', () => {
  it('opens pflege with the partner id', () => {
    expect(resolveNavigationRoute(
      '/verkauf/kunden-stamm/{business_partner_id}?pflege=1',
      { businessPartnerId: 'bp-42' },
    )).toBe('/verkauf/kunden-stamm/bp-42?pflege=1')
  })

  it('refuses pflege when the partner id is missing', () => {
    expect(resolveNavigationRoute(
      '/verkauf/kunden-stamm/{business_partner_id}?pflege=1',
      { entityId: 'cust-1' },
    )).toBeNull()
  })

  it('fills the entity id placeholder', () => {
    expect(resolveNavigationRoute(
      '/crm/kunden/{entity_id}',
      { entityId: 'cust-1' },
    )).toBe('/crm/kunden/cust-1')
  })
})

describe('resolveNavigationRoute mit Feldern des Datensatzes', () => {
  it('fuellt Kunden-ID und Firmennamen fuer den Sprung in die offenen Posten', () => {
    expect(resolveNavigationRoute(
      '/finance/op-debitoren?kunde={entity_id}&kunde_name={entity.firma}',
      { entityId: 'cust-1', entity: { firma: ' Müller & Söhne ' } },
    )).toBe('/finance/op-debitoren?kunde=cust-1&kunde_name=M%C3%BCller%20%26%20S%C3%B6hne')
  })

  it('laesst ein fehlendes Beschriftungsfeld leer, die Kennung bleibt Pflicht', () => {
    expect(resolveNavigationRoute('/finance/op-debitoren?kunde={entity_id}&kunde_name={entity.firma}',
      { entityId: 'cust-1', entity: {} })).toBe('/finance/op-debitoren?kunde=cust-1&kunde_name=')
    expect(resolveNavigationRoute('/finance/op-debitoren?kunde={entity_id}&kunde_name={entity.firma}',
      { entity: { firma: 'X' } })).toBeNull()
  })
})
