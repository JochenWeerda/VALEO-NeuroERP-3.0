import type { ScreenDefinition, ScreenFieldDefinition, ScreenFieldSize } from '../schema'
import type { RenderPlan } from './types'

// Match complete keys only. Labels change with the locale and can be ambiguous.
const groups = {
  document: ['belegnummer', 'belegnr', 'documentnumber', 'invoicenumber', 'orderdate', 'belegdatum'],
  partner: ['customer', 'customerid', 'customername', 'supplierid', 'kunde', 'kundennummer', 'lieferant', 'matchcode'],
  address: ['anschrift', 'lieferanschrift', 'shippingaddress', 'deliveryaddress'],
  payment: ['paymentterms', 'zahlungsbedingungen', 'zahlungsziel', 'skonto'],
  delivery: ['deliveryterms', 'lieferbedingungen', 'lieferdatum', 'deliverydate', 'incoterms'],
  article: ['artikelnummer', 'articleid', 'itemnumber', 'artikelbezeichnung', 'itemname', 'articlename', 'sku'],
  quantity: ['menge', 'quantity', 'qty', 'unit', 'uom', 'einheit', 'mengeneinheit', 'me'],
  price: ['price', 'preis', 'unitprice', 'einzelpreis', 'discount', 'discountpercent', 'rabatt', 'rabattprozent'],
  tax: ['taxcode', 'taxrate', 'vatrate', 'steuersatz', 'steuer', 'mwst'],
  totals: ['netto', 'brutto', 'summe', 'total', 'nettotal', 'grosstotal'],
  status: ['status', 'state', 'belegstatus'],
} as const

export type FieldGroup = keyof typeof groups
const hierarchy: Record<FieldGroup, 'header' | 'details' | 'summary'> = {
  document: 'header', partner: 'header', status: 'header', address: 'details', payment: 'details',
  delivery: 'details', article: 'details', quantity: 'details', price: 'details', tax: 'summary', totals: 'summary',
}
const groupByKey = new Map<string, FieldGroup>()
for (const name of Object.keys(groups) as FieldGroup[]) {
  for (const key of groups[name]) groupByKey.set(key, name)
}

const sizes: ScreenFieldSize[] = ['micro', 'xs', 'sm', 'md', 'lg', 'xl', 'wide', 'full']
const capacities = [7, 10, 15, 22, 32, 50, 80, Infinity]
const formats: Partial<Record<NonNullable<ScreenFieldDefinition['format']>, ScreenFieldSize>> = {
  iban: 'xl', email: 'xl', phone: 'md', currencyCode: 'micro', gln: 'sm',
  gtin: 'sm', sscc: 'md', vatId: 'sm', monthDay: 'xs', hsCode: 'xs',
}

function preferredSize(field: ScreenFieldDefinition, key: string, group?: FieldGroup): ScreenFieldSize {
  if (field.type === 'table' || field.type === 'textarea' || field.renderHint === 'multiLine') return 'full'
  if (field.type === 'lookup' || field.lookupEndpoint) return 'lg'
  if (field.format && Object.prototype.hasOwnProperty.call(formats, field.format)) return formats[field.format] ?? 'adaptive'
  if (field.type === 'percentage' || ['rabattprozent', 'discountpercent', 'taxrate', 'vatrate', 'steuersatz'].includes(key)) return 'xs'
  if (['unit', 'uom', 'einheit', 'mengeneinheit', 'me'].includes(key)) return 'micro'
  if (field.type === 'datetime' || field.unitField || (field.unit?.length ?? 0) > 3) return 'md'
  if (['date', 'currency', 'quantity', 'period'].includes(field.type) || field.unit) return 'sm'
  if (group === 'address') return 'wide'
  if (['artikelbezeichnung', 'articlename', 'itemname', 'customername'].includes(key)) return 'xl'
  if (key === 'matchcode') return 'lg'
  if (group === 'document' || group === 'article' || group === 'partner') return 'md'
  if (field.type === 'number' || group === 'quantity' || group === 'price') return 'sm'
  return 'adaptive'
}

// Length metadata is a display hint only. Never impose an HTML input limit.
export function suggestField(field: ScreenFieldDefinition, maxLength?: number) {
  const key = field.key.replace(/[-_. ]/g, '').toLowerCase()
  const group = groupByKey.get(key) ?? (field.type === 'quantity' ? 'quantity' : undefined)
  if (field.fieldSize) return { group, fieldSize: field.fieldSize }
  const preferred = preferredSize(field, key, group)
  if ('maxLength' in field && typeof field.maxLength === 'number' && Number.isSafeInteger(field.maxLength)) {
    maxLength = Math.max(maxLength ?? 0, field.maxLength)
  }
  if (!maxLength || !Number.isSafeInteger(maxLength) || maxLength < 1) return { group, fieldSize: preferred }
  const minimum = capacities.findIndex(limit => limit >= maxLength)
  return { group, fieldSize: sizes[Math.max(minimum, sizes.indexOf(preferred))] }
}

export function lengthHints(schema: ScreenDefinition) {
  const lengths = new Map<string, number>()
  for (const { fieldKey, rule } of schema.agentContract?.validationRules ?? []) {
    const match = /^maxLength[:=](\d+)$/i.exec(rule)
    const length = Number(match?.[1])
    if (Number.isSafeInteger(length) && length > 0) lengths.set(fieldKey, Math.max(lengths.get(fieldKey) ?? 0, length))
  }
  return lengths
}

// Input height is the space left AFTER header, footer and table chrome.
export function suggestLayout(plan: RenderPlan, width: number, availableHeight: number, rows: Readonly<Record<string, number>>) {
  const mobile = width < 768 || plan.shell.layoutMode === 'mobileStack'
  const fields = Object.values(plan.fieldsByKey).filter(field => field.visible).map(field => ({
    key: field.key, tab: field.tabKey, size: field.fieldSize, group: field.group,
    region: field.group ? hierarchy[field.group] : 'details',
  }))
  const policy = plan.shell.scrollPolicy
  const tables = Object.values(plan.tablesByKey).map(table => {
    const count = rows[table.key]
    const height = Number.isSafeInteger(count) && count >= 0 ? count * table.rowHeight : undefined
    const ownsScroll = !mobile && availableHeight >= 160 && policy?.verticalOwner === 'table' && policy.ownerKey === table.key
    return { key: table.key, height: ownsScroll && height !== undefined ? Math.min(height, availableHeight) : height }
  })
  const owner = mobile || availableHeight < 160 ? 'page' : policy?.verticalOwner ?? 'page'
  return {
    columns: mobile ? 1 : width < 1200 ? 2 : 3,
    density: plan.shell.density,
    owner, tables, fields,
    actions: plan.actions.map(action => ({
      key: action.key, priority: action.kind === 'primary' ? 'primary' : 'secondary', zone: action.zone,
    })),
  }
}
