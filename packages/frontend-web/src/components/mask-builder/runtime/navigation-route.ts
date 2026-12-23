/**
 * Resolves a ScreenDefinition navigationRoute. Missing placeholders stay unresolved.
 *
 * ``{entity.<feld>}`` takes a value of the loaded record (e.g. the customer name for a filter chip); an empty value
 * becomes an empty string, because it only labels a filter and never identifies a record.
 */
export function resolveNavigationRoute(
  template: string,
  values: { entityId?: string; businessPartnerId?: string; entity?: Record<string, unknown> },
): string | null {
  const entityId = (values.entityId ?? '').trim()
  const partnerId = (values.businessPartnerId ?? '').trim()
  if (template.includes('{business_partner_id}') && !partnerId) return null
  if (template.includes('{entity_id}') && !entityId) return null
  return template
    .replaceAll('{entity_id}', encodeURIComponent(entityId))
    .replaceAll('{business_partner_id}', encodeURIComponent(partnerId))
    .replace(/\{entity\.(\w+)\}/g, (_ganz, feld: string) => {
      const wert = values.entity?.[feld]
      return wert == null ? '' : encodeURIComponent(String(wert).trim())
    })
}
