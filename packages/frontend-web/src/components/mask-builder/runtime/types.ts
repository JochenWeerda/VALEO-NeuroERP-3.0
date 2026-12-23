export type FilterOperator =
  | 'eq'      // exact match
  | 'neq'     // not equal
  | 'lt'      // less than
  | 'lte'     // less than or equal
  | 'gt'      // greater than
  | 'gte'     // greater than or equal
  | 'contains' // string contains (case-insensitive)
  | 'in'      // value in list
  | 'between' // range [from, to]

export interface FilterValue {
  op: FilterOperator
  value: unknown
  /** human-readable label for filter chips */
  label?: string
  /** chip label of the field when it is no visible column (filter taken over from the address bar) */
  fieldLabel?: string
}

/** Machine-readable filter structure — both human UI chips and agent queries derive from this */
export interface FilterPlan {
  [columnKey: string]: FilterValue
}

export interface TableQueryState {
  presetFilters?: Record<string, string>
  complete?: boolean
  page: number
  pageSize: number
  sort?: string
  sortDir?: 'asc' | 'desc'
  q?: string
  /** Structured per-column filters. Serialized as filter_plan=<JSON> at the HTTP boundary. */
  filterPlan?: FilterPlan
}

export interface TableBinding {
  tableKey: string
  sourceKey?: string
  endpoint: string
  requiresServerQuery: boolean
  /** Ohne Serverblaetterung: einmal bis `fetchLimit` laden, Suche/Filter/Sortierung/Seite im Browser. */
  clientQuery?: boolean
  fetchLimit?: number
  staleTimeMs?: number
}

export interface LookupCreateAction {
  label: string
  onCreate: () => void
}

export interface LookupBinding {
  fieldKey: string
  lookupEndpoint: string
  minSearchChars: number
  resultLimit: number
  cacheTtlMs: number
  debounceMs: number
  /** Neuanlage mit Ruecksprung (Datenquelle mit ``createRoute``). */
  create?: LookupCreateAction
  /** Anzeige fuer einen von aussen gesetzten Wert (nach der Neuanlage). */
  selectedLabel?: string
}

export interface EntityBinding {
  entityId?: string
  entityEndpoint?: string
  sharedEntityEndpoint?: string
}

export interface ActionBinding {
  actionKey: string
  endpoint?: string
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  permission?: string
}

export interface DataBindingPlan {
  screenId: string
  entityBinding: EntityBinding
  tableBindings: Record<string, TableBinding>
  lookupBindings: Record<string, LookupBinding>
  actionBindings: Record<string, ActionBinding>
}
