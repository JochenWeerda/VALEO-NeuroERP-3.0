import { describe, expect, it } from 'vitest'
import { fillSummaryFromEntity } from '@/components/mask-builder/runtime/useUniversalMaskRuntime'

describe('fillSummaryFromEntity', () => {
  it('fuellt offene Kennzahlen aus dem Datensatz und laesst Serverwerte stehen', () => {
    const items = [
      { key: 'article_number', label: 'Artikel-Nr.', value: null },
      { key: 'available_stock', label: 'Verfuegbar', value: 7 },
      { key: 'sales_price', label: 'Verkaufspreis', value: null },
      { key: 'merkmale', label: 'Merkmale', value: null },
    ]
    const werte = fillSummaryFromEntity(items, { article_number: 'WW-1', available_stock: 3, sales_price: null, merkmale: {} })
      .map((item) => item.value)
    expect(werte).toEqual(['WW-1', 7, null, null])
    expect(fillSummaryFromEntity(items, undefined)).toEqual(items)
  })
})
