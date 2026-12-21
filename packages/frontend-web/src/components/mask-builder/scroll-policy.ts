import type { ScreenDefinition } from './schema'

export interface ScrollPolicy {
  verticalOwner: 'page' | 'table' | 'activeTab' | 'content' | 'dialog'
  ownerKey?: string
  preventNestedScroll: true
  horizontalScroll: 'none' | 'tableOnly'
  fallback: 'page'
  preserveScrollPosition: boolean
  stickyTableHeader: boolean
}

export function resolveScrollPolicy(screen: ScreenDefinition): ScrollPolicy {
  const requested = screen.layout?.scrollPolicy
  const tables = screen.tables ?? []
  const verticalOwner = requested?.verticalOwner ?? (
    screen.layout?.preferredMode === 'mobileStack' || screen.mode === 'cockpit' ? 'page'
      : screen.layout?.floorplan === 'transaction' && tables.length ? 'table'
      : screen.layout?.floorplan === 'analyticalList' ? 'content'
      : screen.mode === 'detail' && (screen.tabs?.length ?? 0) > 1 ? 'activeTab'
        : tables.length ? 'table' : 'page')
  const ownerKey = requested?.ownerKey ?? (verticalOwner === 'table' ? tables[0]?.key : undefined)
  if (verticalOwner === 'table' && ownerKey && !tables.some(table => table.key === ownerKey)) {
    throw new Error(`Unbekannte Scrolltabelle: ${  ownerKey}`)
  }
  return {
    verticalOwner, ownerKey, preventNestedScroll: true, fallback: 'page',
    horizontalScroll: requested?.horizontalScroll ?? 'tableOnly',
    preserveScrollPosition: requested?.preserveScrollPosition ?? true,
    stickyTableHeader: requested?.stickyTableHeader ?? true,
  }
}
