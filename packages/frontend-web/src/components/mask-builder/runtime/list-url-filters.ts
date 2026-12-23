import type { ListExperience } from '../schema'
import type { FilterPlan } from './types'

/**
 * Filter aus der Adresszeile (Sprung aus einer anderen Maske, z. B. Kundenakte -> OP-Liste).
 *
 * Nur deklarierte Parameter (``listExperience.urlFilters``) wirken, und nur exakt (``eq``): Ein freier Parameter
 * kann so keine Spalte filtern, die die Maske nicht freigibt. Fremde Felder des bestehenden Filterplans bleiben.
 */
export function urlFilterPlan(
  filters: ListExperience['urlFilters'],
  query: URLSearchParams,
  current: FilterPlan | undefined,
): FilterPlan | undefined {
  if (!filters?.length) return current
  const next: FilterPlan = { ...current }
  for (const filter of filters) delete next[filter.field]
  for (const filter of filters) {
    const value = query.get(filter.param)?.trim()
    if (!value) continue
    const label = filter.labelParam ? query.get(filter.labelParam)?.trim() : undefined
    next[filter.field] = { op: 'eq', value, label: label || value, fieldLabel: filter.label }
  }
  return Object.keys(next).length ? next : undefined
}
