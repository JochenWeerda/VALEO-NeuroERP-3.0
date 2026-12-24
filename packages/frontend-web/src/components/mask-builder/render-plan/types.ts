import type {
  ScreenDefinition,
  ScreenTableMap,
  DocumentScreenVariantRef,
  MaskScreenVariantRef,
  ListExperience,
  ScreenDomain,
  ScreenColumnNavigation,
  ScreenCalendarView,
  ScreenContextRail,
  ScreenContextRailSection,
  ScreenDensity,
  ScreenFieldType,
  ScreenFieldDefinition,
  ScreenFloorplan,
  ScreenLayoutMode,
  ScreenMode,
  ScreenSectionNavigation,
  ScreenSummaryItem,
  ScreenSummaryPlacement,
  ScreenActionZone,
  ScreenCondition,
  ScreenTableProfile,
  ScreenTwinMetricKind,
  ScreenVoiceProvider,
  ScreenSpecializedComponent,
} from '../schema'

export type RenderComponentKind =
  | 'table'
  | 'text'
  | 'number'
  | 'date'
  | 'datetime'
  | 'boolean'
  | 'select'
  | 'multiselect'
  | 'textarea'
  | 'stringList'
  | 'file'
  | 'lookup'
  | 'currency'
  | 'percentage'
  | 'quantity'
  | 'period'
  | 'password'

export interface RenderShellPlan {
  title: string
  subtitle?: string
  identityField?: string
  domain: ScreenDomain
  mode: ScreenMode
  layoutMode: ScreenLayoutMode
  mobileMode: ScreenLayoutMode
  touchTargetPx: number
  floorplan: ScreenFloorplan
  columnNavigation?: ScreenColumnNavigation
  /** `anchors`: durchgehende Belegseite; Kopf und Fussleiste bleiben stehen, der Kopf schrumpft beim Scrollen. */
  sectionNavigation: ScreenSectionNavigation
  density: ScreenDensity
  contextRail: ScreenContextRail
  contextRailSections: ScreenContextRailSection[]
  tableProfile: ScreenTableProfile
  summaryPlacement: ScreenSummaryPlacement
  statusPlacement: 'beforeFields' | 'afterFields'
  scrollPolicy?: import("../scroll-policy").ScrollPolicy
  stickyHeader: boolean
  stickyFooter: boolean
  summaryEndpoint?: string
  voice?: {
    enabled: boolean
    provider: ScreenVoiceProvider
  }
  processRibbon?: RenderProcessRibbonPlan
  processRibbonWarnings?: string[]
}

export type RenderProcessStepState = 'done' | 'current' | 'upcoming'

export interface RenderProcessRibbonStep {
  key: string
  label: string
  screenId: string
  routePath: string
  state: RenderProcessStepState
}

export interface RenderProcessRibbonPlan {
  chainId: string
  label: string
  steps: RenderProcessRibbonStep[]
}

export interface RenderSummarySlot {
  key: string
  label: string
  kind?: ScreenSummaryItem['kind']
  tone?: 'neutral' | 'success' | 'warning' | 'danger'
}

export interface RenderTabPlan {
  key: string
  label: string
  lazy: boolean
  keepAlive: boolean
  order: number
  /** Nur auf der durchgehenden Seite: Abschnitt startet zugeklappt. */
  collapsed?: boolean
}

/** Kompilierte cockpit-Kachel (UIX-061) — navigierbar, optional mit Zaehler. */
export interface RenderTilePlan {
  key: string
  label: string
  /** Aufgeloeste Ziel-Route inkl. angehaengter Filter-Query. */
  targetPath: string
  targetScreenId: string
  countEndpoint?: string
  tone: 'neutral' | 'warning' | 'danger'
}

export interface RenderCalendarLayerPlan {
  key: string
  label: string
  defaultVisible: boolean
}

export interface RenderCalendarPlan {
  endpoint: string
  reprojectEndpoint?: string
  icsTokenEndpoint?: string
  defaultView: ScreenCalendarView
  deadlineBandDays: number
  layers: RenderCalendarLayerPlan[]
}

export interface RenderTwinMetricPlan {
  key: string
  label: string
  kind: ScreenTwinMetricKind
  warnAbove?: number
}

export interface RenderTwinPlan {
  endpoint: string
  planId: string
  cacheTtlSeconds: number
  activateRouteTemplate: string
  activateScreenId?: string
  metrics: RenderTwinMetricPlan[]
}

export interface RenderTabContentPlan {
  tabKey: string
  fieldKeys: string[]
  tableKeys: string[]
}

export interface RenderFieldPlan {
  currencyField?: string
  unit?: string
  unitField?: string
  format?: ScreenFieldDefinition['format']
  computed?: ScreenFieldDefinition['computed']
  lookupEndpoint?: string
  suggestOnFocus?: boolean
  fillEndpoint?: string
  createEndpoint?: string
  createLabel?: string
  createFields?: ScreenFieldDefinition[]
  key: string
  label: string
  group?: import('./layout-optimizer').FieldGroup
  fieldSize?: ScreenFieldDefinition['fieldSize']
  componentKind: RenderComponentKind
  dataPath: string
  tabKey?: string
  order: number
  required: boolean
  readOnly: boolean
  visible: boolean
  placeholder?: string
  helpText?: string
  options?: Array<{ value: string | number; label: string }>
  dataSourceKey?: string
  minSearchChars: number
  rowFields?: ScreenFieldDefinition[]
  tableEditing?: ScreenFieldDefinition['tableEditing']
  fileContent?: ScreenFieldDefinition['fileContent']
  renderHint?: 'singleLine' | 'multiLine' | 'compact' | 'touch'
}

export type RenderColumnKind =
  | 'text'
  | 'number'
  | 'currency'
  | 'date'
  | 'datetime'
  | 'status'
  | 'boolean'
  | 'quantity'
  | 'percentage'

export type RenderColumnPriority = 'primary' | 'secondary' | 'tertiary'

export interface RenderTableColumnPlan {
  key: string
  label: string
  width?: number
  numeric?: boolean
  sortable?: boolean
  filterable?: boolean
  renderKind?: RenderColumnKind
  currencyField?: string
  unit?: string
  unitField?: string
  displayUnit?: string
  pricePer?: string
  displayPricePer?: string
  computed?: ScreenFieldDefinition['computed']
  aggregate?: 'sum'
  defaultSort?: 'asc' | 'desc'
  priority?: RenderColumnPriority
}

export interface RenderTableVariant {
  key: string
  label: string
  filters?: Record<string, string>
}

export interface RenderTablePlan {
  key: string
  label: string
  tabKey?: string
  columns: RenderTableColumnPlan[]
  /** Vollstaendige Spaltenbasis fuer Nutzer-Overlays; `columns` kann gefiltert sein. */
  availableColumns?: RenderTableColumnPlan[]
  dataSourceKey?: string
  pageSize: number
  virtualized: boolean
  rowHeight: number
  serverPagination: boolean
  tableProfile: ScreenTableProfile
  rowRouteTemplate?: string
  rowActions?: Array<{
    key: string
    label: string
    command?: string
    dangerLevel?: 'safe' | 'moderate' | 'high' | 'critical' | 'destructive'
    requiresConfirmation?: boolean
    enabledWhen?: ScreenCondition
    visibleWhen?: { field: string; values: Array<string | number | boolean> }
    disabledWhen?: { field: string; values: Array<string | number | boolean> }
    localRowPatch?: { identityField: string; field: string; value: string | number | boolean }
  }>
  bulkActions?: Array<{
    key: string
    label: string
    dangerLevel?: 'safe' | 'moderate' | 'high' | 'critical' | 'destructive'
    /** Kommandoweg der Sammelaktion; der Rumpf traegt die markierten Zeilen als ``ids``. */
    commandEndpoint?: string
    method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
    requiresConfirmation?: boolean
  }>
  /** Aufgeloestes Detailband der gewaehlten Zeile; `fields` ist nie leer. */
  rowDetail?: { fields: Array<{ key: string; label: string; renderKind?: RenderColumnKind }> }
  /** Karte der Zeilen (Breite/Laenge aus Feldern), siehe ScreenTableDefinition.map */
  map?: ScreenTableMap
  /** Aktive Nutzer-Variante (UIX-071 Overlay) */
  activeVariant?: string
  /** Nutzer-definierte Varianten (UIX-071 Overlay) */
  customVariants?: RenderTableVariant[]
}

export interface RenderActionPlan {
  surfaceOnly?: boolean
  requiresExpectedVersion?: boolean
  requiresIdempotencyKey?: boolean
  key: string
  label: string
  kind: 'primary' | 'secondary' | 'danger' | 'workflow'
  disabled: boolean
  dangerLevel?: 'safe' | 'moderate' | 'high' | 'critical' | 'destructive'
  requiresConfirmation?: boolean
  auditReasonRequired?: boolean
  humanApprovalRequired?: boolean
  zone: ScreenActionZone
  keyboardShortcut?: string
  command?: string
  enabledWhen?: ScreenCondition
}

export interface RenderInteractionPlan {
  enterMovesFocus: boolean
}

export interface RenderWorkflowPlan {
  processKey?: string
  status?: string
  nextActionKey?: string
  auditRequired?: boolean
  evidenceRequired?: boolean
  /** FSX-030: geordnete Phasen fuer das Prozessband (Ebene 1). */
  phases?: Array<{ key: string; label: string }>
  /** FSX-030: Belegart fuer die Fallsuche (FSX-010). */
  documentType?: string
}

export interface RenderPerformancePlan {
  initialPayloadBudgetKb: number
  requiresLazyTabs: boolean
  requiresVirtualTables: boolean
  lookupMinChars: number
  lookupResultLimit: number
  lookupCacheTtlMs: number
  lookupDebounceMs: number
}

export interface RenderPlan {
  flowSpineCatalog?: ScreenDefinition['flowSpineCatalog']
  flowSpineWorkspace?: ScreenDefinition['flowSpineWorkspace']
  listExperience?: ListExperience
  documentVariant?: DocumentScreenVariantRef
  maskVariant?: MaskScreenVariantRef
  cacheKey: string
  screenId: string
  schemaVersion: number
  shell: RenderShellPlan
  summarySlots: RenderSummarySlot[]
  summaryItems: ScreenSummaryItem[]
  tiles: RenderTilePlan[]
  calendar?: RenderCalendarPlan
  sourceProposals?: { contextKey: string }
  specialized?: ScreenSpecializedComponent
  twin?: RenderTwinPlan
  visibleTabs: RenderTabPlan[]
  tabContent: Record<string, RenderTabContentPlan>
  rootFieldKeys: string[]
  fieldsByKey: Record<string, RenderFieldPlan>
  fieldsByTab: Record<string, RenderFieldPlan[]>
  rootTableKeys: string[]
  tablesByKey: Record<string, RenderTablePlan>
  tablesByTab: Record<string, RenderTablePlan[]>
  actions: RenderActionPlan[]
  interaction: RenderInteractionPlan
  workflow?: RenderWorkflowPlan
  performance: RenderPerformancePlan
  /** Vom Nutzer eingeklappte Sektionen (UIX-071 Overlay) */
  collapsedSections?: string[]
  /** Overlay-Keys ohne Entsprechung im Plan → Rail-Hinweis "Anpassung pruefen" (UIX-071) */
  overlayInvalidPaths?: string[]
}

export function fieldTypeToComponentKind(type: ScreenFieldType, structuredTable = false): RenderComponentKind {
  if (type === 'table' && !structuredTable) return 'text'
  return type
}
