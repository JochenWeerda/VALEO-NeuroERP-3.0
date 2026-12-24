import { lengthHints, suggestField } from './layout-optimizer'
import { resolveScrollPolicy } from "../scroll-policy"
import {
  resolveContextRailSections,
  validateScreenDefinition,
  validateMaskVariantBinding,
  type ScreenActionDefinition,
  type ScreenDefinition,
  type ScreenFieldDefinition,
  type ScreenDensity,
  type ScreenTabDefinition,
  type ScreenTableDefinition,
  type ScreenTableProfile,
  type ScreenTileDefinition,
} from '../schema'
import { defaultColumnNavigation, FLOORPLAN_RULES, resolveSectionNavigation, ROW_DETAIL_MIN_COLUMNS } from '../floorplans'
import { compileProcessRibbon, type ProcessChain } from '../renderers/process-ribbon'
import { buildRenderPlanCacheKey, type CompileContext } from './compile-context'
import { globalRenderPlanCache } from './cache'
import { validTextFileDefinitions } from '../runtime/text-file-contract'
import { columnExtras, fieldExtras } from './field-extras'
import { fieldTypeToComponentKind, type RenderActionPlan, type RenderCalendarPlan, type RenderFieldPlan, type RenderPlan, type RenderProcessRibbonPlan, type RenderTabContentPlan, type RenderTabPlan, type RenderTablePlan, type RenderTilePlan, type RenderTwinPlan } from './types'

const DEFAULT_LOOKUP_MIN_CHARS = 2
const DEFAULT_LOOKUP_RESULT_LIMIT = 25
const DEFAULT_LOOKUP_CACHE_TTL_MS = 900_000
const DEFAULT_LOOKUP_DEBOUNCE_MS = 300
const DEFAULT_PAGE_SIZE = 25
const MAX_PAGE_SIZE = 50

function compileField(
  field: ScreenFieldDefinition,
  order: number,
  tabKey?: string,
  performanceLookupMinChars = DEFAULT_LOOKUP_MIN_CHARS,
  hints?: ReadonlyMap<string, number>,
): RenderFieldPlan {
  return {
    key: field.key,
    label: field.label,
    fieldSize: field.fieldSize,
    ...(hints ? suggestField(field, hints.get(field.key)) : {}),
    componentKind: fieldTypeToComponentKind(field.type, field.rowFields !== undefined || field.tableEditing !== undefined),
    dataPath: field.key,
    tabKey,
    order,
    required: field.required ?? false,
    // Ein rechnendes Feld ist nie eingebbar.
    readOnly: (field.readOnly ?? false) || field.computed !== undefined,
    visible: true,
    placeholder: field.placeholder,
    helpText: field.helpText,
    options: field.options,
    dataSourceKey: field.dataSourceKey,
    minSearchChars: field.minSearchChars ?? performanceLookupMinChars,
    renderHint: field.renderHint,
    currencyField: field.currencyField,
    ...fieldExtras(field),
    rowFields: field.rowFields,
    tableEditing: field.tableEditing,
    ...(field.fileContent !== undefined ? { fileContent: field.fileContent } : {}),
  }
}

function compileRowDetail(table: ScreenTableDefinition, onePage: boolean): RenderTablePlan['rowDetail'] {
  const declared = table.rowDetail
  if (declared === false) return undefined
  if (!declared && !(onePage && table.columns.length >= ROW_DETAIL_MIN_COLUMNS)) return undefined
  return {
    fields: declared?.fields?.length
      ? declared.fields.map((field) => ({ key: field.key, label: field.label, renderKind: field.renderKind }))
      : table.columns.map((column) => ({ key: column.key, label: column.label, renderKind: column.renderKind })),
  }
}

function compileTable(
  table: ScreenTableDefinition,
  tableProfile: ScreenTableProfile,
  density: ScreenDensity,
  onePage: boolean,
  permissions: string[],
  tabKey?: string,
): RenderTablePlan {
  const pageSize = Math.min(table.pageSize ?? DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE)
  const declaredRowHeight = table.rowHeight ?? (density === 'expertDense' ? 36 : density === 'compact' ? 44 : 52)
  const denseRowHeight = density === 'expertDense'
    ? Math.min(declaredRowHeight, 36)
    : density === 'compact'
      ? Math.min(declaredRowHeight, 44)
      : Math.max(declaredRowHeight, 52)
  const rowActions = table.rowActions?.filter((action) => !action.permission || permissions.includes(action.permission))
  // A 44px action target plus cell padding must fit inside its virtual row.
  const rowHeight = rowActions?.length ? Math.max(denseRowHeight, 52) : denseRowHeight
  return {
    key: table.key,
    label: table.label,
    tabKey,
    columns: table.columns.map((column) => ({
      key: column.key,
      label: column.label,
      width: column.width,
      numeric: column.numeric,
      sortable: column.sortable,
      filterable: column.filterable,
      renderKind: column.renderKind,
      currencyField: column.currencyField,
      ...columnExtras(column),
      defaultSort: column.defaultSort,
      priority: column.priority,
    })),
    dataSourceKey: table.dataSourceKey,
    pageSize,
    virtualized: table.virtualized ?? true,
    rowHeight,
    serverPagination: table.serverPagination ?? true,
    tableProfile,
    rowRouteTemplate: table.rowRouteTemplate,
    // Zeilenaktionen wie Kopfaktionen nur mit Recht (Rollen-Projektion der Kommandowege).
    rowActions,
    bulkActions: table.bulkActions,
    rowDetail: compileRowDetail(table, onePage),
    map: table.map,
  }
}

function filterVisibleTabs(
  tabs: ScreenTabDefinition[],
  availableTabs: string[] | undefined,
): ScreenTabDefinition[] {
  if (!availableTabs || availableTabs.length === 0) return tabs
  const allowed = new Set(availableTabs)
  return tabs.filter((tab) => allowed.has(tab.key))
}

function filterActionsByPermission(
  actions: ScreenActionDefinition[],
  permissions: string[],
): RenderActionPlan[] {
  return actions
    .filter((action) => !action.permission || permissions.includes(action.permission))
    .map((action) => ({
      key: action.key,
      label: action.label,
      kind: action.kind ?? 'secondary',
      disabled: action.disabled ?? false,
      surfaceOnly: action.surfaceOnly,
      dangerLevel: action.dangerLevel,
      requiresConfirmation: action.requiresConfirmation,
      auditReasonRequired: action.auditReasonRequired,
      requiresExpectedVersion: action.requiresExpectedVersion,
      requiresIdempotencyKey: action.requiresIdempotencyKey,
      humanApprovalRequired: action.humanApprovalRequired,
      zone: action.zone ?? 'header',
      keyboardShortcut: action.keyboardShortcut,
      command: action.command,
      enabledWhen: action.enabledWhen,
    }))
}

/**
 * Kompiliert cockpit-Kacheln (UIX-061): baut die Ziel-Route inkl. Filter-Query.
 * Die Reihenfolge kommt bereits saisonal sortiert vom Backend; Kacheln ohne
 * aufgeloeste targetRoute werden verworfen (kein toter Link).
 */
export function compileTiles(schema: ScreenDefinition): RenderTilePlan[] {
  const tiles: ScreenTileDefinition[] = schema.tiles ?? []
  const plans: RenderTilePlan[] = []
  for (const tile of tiles) {
    const base = tile.targetRoute ?? ''
    if (!base) continue
    const filters = tile.targetFilters ?? {}
    const query = new URLSearchParams(filters).toString()
    plans.push({
      key: tile.key,
      label: tile.label,
      targetScreenId: tile.targetScreenId,
      targetPath: query ? `${base}${base.includes('?') ? '&' : '?'}${query}` : base,
      countEndpoint: tile.countEndpoint,
      tone: tile.tone ?? 'neutral',
    })
  }
  return plans
}

export function compileCalendar(schema: ScreenDefinition): RenderCalendarPlan | undefined {
  const calendar = schema.calendar
  if (!calendar?.endpoint || calendar.layers.length === 0) return undefined
  return {
    endpoint: calendar.endpoint,
    reprojectEndpoint: calendar.reprojectEndpoint,
    icsTokenEndpoint: calendar.icsTokenEndpoint,
    defaultView: calendar.defaultView ?? 'agenda',
    deadlineBandDays: calendar.deadlineBandDays ?? 14,
    layers: calendar.layers.map((layer) => ({
      key: layer.key,
      label: layer.label,
      defaultVisible: layer.defaultVisible ?? true,
    })),
  }
}

export function compileProcessRibbonPlan(schema: ScreenDefinition): {
  ribbon?: RenderProcessRibbonPlan
  warnings: string[]
} {
  const ref = schema.processChain
  if (!ref?.chainId?.trim()) return { warnings: [] }

  const chains = (schema.processChains ?? {}) as Record<string, ProcessChain>
  const resolveRoute = (screenId: string): string | undefined => {
    for (const chain of Object.values(chains)) {
      const step = chain.steps.find((item) => item.screenId === screenId) as { routePath?: string } | undefined
      const path = step?.routePath?.trim()
      if (path) return path
    }
    return undefined
  }
  const { ribbon, warnings } = compileProcessRibbon(ref.chainId.trim(), ref.stepKey, chains, resolveRoute)
  return { ribbon: ribbon ?? undefined, warnings }
}

export function compileTwin(schema: ScreenDefinition): RenderTwinPlan | undefined {
  const twin = schema.twin
  if (!twin?.endpoint) return undefined
  return {
    endpoint: twin.endpoint,
    planId: twin.planId ?? schema.id,
    cacheTtlSeconds: twin.cacheTtlSeconds ?? 30,
    activateRouteTemplate: twin.activateRouteTemplate ?? '/lager/silo-zellen/{cellId}',
    activateScreenId: twin.activateScreenId,
    metrics: twin.metrics ?? [
      { key: 'fill_pct', label: 'Fuellstand', kind: 'percent', warnAbove: 90 },
      { key: 'locked', label: 'Gesperrt', kind: 'flag' },
      { key: 'qs_status', label: 'QS', kind: 'status' },
    ],
  }
}

function schemaVolatility(schema: ScreenDefinition): string {
  // Studio edits retain the same screen ID/version until they are saved. All
  // editable field/table/tab/layout contracts must participate in this cache.
  const structure = JSON.stringify({ title: schema.title, subtitle: schema.subtitle, flowSpineCatalog: schema.flowSpineCatalog, flowSpineWorkspace: schema.flowSpineWorkspace, listExperience: schema.listExperience, actions: schema.actions, documentVariant: schema.documentVariant, maskVariant: schema.maskVariant, fields: schema.fields, tables: schema.tables, tabs: schema.tabs, layout: schema.layout, dataSources: schema.dataSources, specialized: schema.specialized })
  const summary = (schema.summary ?? []).map((item) => `${item.key}:${String(item.value)}`).join(',')
  const options = (schema.fields ?? []).map((field) => (
    // Auch die Beschriftung: Eine Auswahl kann bei gleichen Werten neu beschriftet werden (Vorschlagshinweis).
    field.options ? `${field.key}=${field.options.map((option) => `${String(option.value)}~${option.label}`).join('|')}` : ''
  )).join(';')
  const actions = (schema.actions ?? []).map((action) => `${action.key}${action.disabled ? '!' : ''}${action.surfaceOnly ? ':surface' : ''}`).join(',')
  // Schreibschutz und Untertitel aendern sich zur Laufzeit (ein geladener Datensatz sperrt sein
  // Schluesselfeld). Ohne sie im Schluessel lieferte der Cache den Plan des vorigen Zustands.
  const readOnly = (schema.fields ?? []).filter((field) => field.readOnly).map((field) => field.key).join(',')
  return `${JSON.stringify(schema.title)}#${summary}#${options}#${actions}#${schema.layout?.density ?? ''}#${readOnly}#${schema.subtitle ?? ''}#${structure}`
}

export function compileRenderPlan(
  schema: ScreenDefinition,
  context: CompileContext,
): RenderPlan {
  const definitionErrors = validateScreenDefinition(schema)
  const fieldSizeError = definitionErrors.find((error) => error.includes('invalid fieldSize'))
  if (fieldSizeError) throw new Error(fieldSizeError)
  if (validateMaskVariantBinding(schema).length) {
    throw new Error('Invalid mask family binding')
  }
  if (!validTextFileDefinitions(schema)) throw new Error('Invalid text file content contract')
  if (schema.listExperience !== undefined && definitionErrors.includes('listExperience is invalid')) {
    throw new Error('Invalid declarative list experience')
  }
  if (definitionErrors.includes('fileContent is invalid')) throw new Error('Invalid text file contract')
  if (schema.specialized && definitionErrors.some(error => error.startsWith('specialized'))) throw new Error('Invalid native specialized contract')
  if (schema.flowSpineWorkspace !== undefined && definitionErrors.includes('flowSpineWorkspace is invalid')) throw new Error('Invalid process workspace contract')
  if (schema.flowSpineCatalog !== undefined && definitionErrors.includes('flowSpineCatalog is invalid')) throw new Error('Invalid process catalog contract')
  const hints = context.featureFlags?.flags?.semanticLayout === true ? lengthHints(schema) : undefined
  const cacheKey = `${buildRenderPlanCacheKey(context)}::${schemaVolatility(schema)}${hints ? JSON.stringify([...hints]) : ''}`
  const cached = globalRenderPlanCache.get(cacheKey)
  if (cached && cached.screenId === schema.id) {
    return cached
  }

  const lookupMinChars =
    schema.performance?.lookupMinChars ?? DEFAULT_LOOKUP_MIN_CHARS
  const floorplan = schema.layout?.floorplan ?? (
    schema.mode === 'list' ? 'worklist' :
    schema.mode === 'cockpit' ? 'cockpit' :
    schema.mode === 'wizard' ? 'wizard' :
    schema.mode === 'workflow' ? 'transaction' :
    'objectPage'
  )
  const density = schema.layout?.density ?? 'compact'
  if (schema.layout?.columnNavigation && schema.layout.columnNavigation !== 'single' && !FLOORPLAN_RULES[floorplan].allowsColumns) {
    throw new Error('Column navigation is not supported for this floorplan')
  }
  const contextRail = schema.layout?.contextRail ?? (
    floorplan === 'worklist' || floorplan === 'analyticalList' ? 'none' : 'combined'
  )
  const contextRailSections = resolveContextRailSections(contextRail, schema.layout?.contextRailSections)
  const tableProfile = schema.layout?.tableProfile ?? 'standard'
  const performance = {
    initialPayloadBudgetKb: schema.performance?.initialPayloadBudgetKb ?? 64,
    requiresLazyTabs: schema.performance?.requiresLazyTabs ?? true,
    requiresVirtualTables: schema.performance?.requiresVirtualTables ?? true,
    lookupMinChars,
    lookupResultLimit: DEFAULT_LOOKUP_RESULT_LIMIT,
    lookupCacheTtlMs: DEFAULT_LOOKUP_CACHE_TTL_MS,
    lookupDebounceMs: DEFAULT_LOOKUP_DEBOUNCE_MS,
  }

  const fieldsByKey: Record<string, RenderFieldPlan> = {}
  const fieldsByTab: Record<string, RenderFieldPlan[]> = {}
  const tablesByKey: Record<string, RenderTablePlan> = {}
  const tablesByTab: Record<string, RenderTablePlan[]> = {}
  const tabContent: Record<string, RenderTabContentPlan> = {}

  const rootFields = (schema.fields ?? []).map((field, index) =>
    compileField(field, index, undefined, lookupMinChars, hints),
  )
  for (const field of rootFields) {
    fieldsByKey[field.key] = field
  }

  const hasTables = (schema.tables?.length ?? 0) > 0 || (schema.tabs ?? []).some((tab) => (tab.tables?.length ?? 0) > 0)
  const columnNavigation = defaultColumnNavigation(floorplan, hasTables,
    schema.layout?.columnNavigation ?? (schema.layout?.tableProfile === 'audit' ? 'single' : undefined))
  const sectionNavigation = resolveSectionNavigation(floorplan, columnNavigation, schema.layout?.sectionNavigation)
  const onePage = sectionNavigation === 'anchors'

  const rootTables = (schema.tables ?? []).map((table) => compileTable(table, tableProfile, density, onePage, context.auth.permissions))
  for (const table of rootTables) {
    tablesByKey[table.key] = table
  }

  const visibleTabDefs = filterVisibleTabs(schema.tabs ?? [], context.summary?.availableTabs)
  const visibleTabs: RenderTabPlan[] = visibleTabDefs.map((tab, index) => ({
    key: tab.key,
    label: tab.label,
    lazy: tab.lazy ?? true,
    keepAlive: tab.keepAlive ?? true,
    order: index,
    ...(tab.collapsed ? { collapsed: true } : {}),
  }))

  for (const tab of visibleTabDefs) {
    const tabFields = (tab.fields ?? []).map((field, index) =>
      compileField(field, index, tab.key, lookupMinChars, hints),
    )
    fieldsByTab[tab.key] = tabFields
    for (const field of tabFields) {
      fieldsByKey[field.key] = field
    }

    const tabTables = (tab.tables ?? []).map((table) => compileTable(table, tableProfile, density, onePage, context.auth.permissions, tab.key))
    tablesByTab[tab.key] = tabTables
    for (const table of tabTables) {
      tablesByKey[table.key] = table
    }

    tabContent[tab.key] = {
      tabKey: tab.key,
      fieldKeys: tabFields.map((field) => field.key),
      tableKeys: tabTables.map((table) => table.key),
    }
  }

  const processRibbon = compileProcessRibbonPlan(schema)

  const plan: RenderPlan = {
    flowSpineCatalog: schema.flowSpineCatalog,
    flowSpineWorkspace: schema.flowSpineWorkspace,
    listExperience: schema.listExperience,
    documentVariant: schema.documentVariant ? { ...schema.documentVariant } : undefined,
    maskVariant: schema.maskVariant ? { ...schema.maskVariant } : undefined,
    cacheKey,
    screenId: schema.id,
    schemaVersion: context.schemaVersion,
    shell: {
      scrollPolicy: resolveScrollPolicy(schema),
      title: context.summary?.title ?? schema.title,
      subtitle: context.summary?.subtitle ?? schema.subtitle,
      identityField: schema.identityField,
      domain: schema.domain,
      mode: schema.mode,
      layoutMode: schema.layout?.preferredMode ?? 'desktopDense',
      mobileMode: schema.layout?.mobileMode ?? 'mobileStack',
      touchTargetPx: schema.layout?.touchTargetPx ?? 44,
      floorplan,
      columnNavigation,
      sectionNavigation,
      density,
      contextRail,
      contextRailSections,
      tableProfile,
      summaryPlacement: schema.layout?.summaryPlacement ?? 'header',
      statusPlacement: schema.layout?.statusPlacement ?? 'beforeFields',
      stickyHeader: schema.layout?.stickyHeader ?? onePage,
      stickyFooter: schema.layout?.stickyFooter ?? onePage,
      summaryEndpoint: schema.summaryEndpoint,
      voice: {
        enabled: schema.voice?.enabled ?? true,
        provider: schema.voice?.provider ?? 'webspeech',
      },
      processRibbon: processRibbon.ribbon,
      processRibbonWarnings: processRibbon.warnings.length > 0 ? processRibbon.warnings : undefined,
    },
    summarySlots: (context.summary?.summaryItems ?? schema.summary ?? []).map((item) => ({
      key: item.key,
      label: item.label,
      kind: item.kind,
      tone: item.tone,
    })),
    summaryItems: context.summary?.summaryItems ?? schema.summary ?? [],
    tiles: compileTiles(schema),
    calendar: compileCalendar(schema),
    twin: compileTwin(schema),
    sourceProposals: schema.sourceProposals ? { ...schema.sourceProposals } : undefined,
    specialized: schema.specialized ? { ...schema.specialized, events: schema.specialized.events ? [...schema.specialized.events] : undefined, permissions: schema.specialized.permissions ? [...schema.specialized.permissions] : undefined } : undefined,
    visibleTabs,
    tabContent,
    rootFieldKeys: rootFields.map((field) => field.key),
    fieldsByKey,
    fieldsByTab,
    rootTableKeys: rootTables.map((table) => table.key),
    tablesByKey,
    tablesByTab,
    actions: filterActionsByPermission(schema.actions ?? [], context.auth.permissions),
    interaction: {
      enterMovesFocus: schema.interaction?.enterMovesFocus ?? false,
    },
    workflow: schema.workflow
      ? {
          processKey: schema.workflow.processKey,
          status: schema.workflow.status,
          nextActionKey: schema.workflow.nextActionKey,
          auditRequired: schema.workflow.auditRequired,
          evidenceRequired: schema.workflow.evidenceRequired,
          // FSX-030: Prozessband und Belegbindung wandern mit in den RenderPlan,
          // damit die Masken sie ohne eigenes JSX erhalten.
          phases: schema.workflow.phases,
          documentType: schema.workflow.documentType,
        }
      : undefined,
    performance,
  }

  globalRenderPlanCache.set(cacheKey, plan)
  return plan
}

export function compileRenderPlanFromScreenDefinition(
  schema: ScreenDefinition,
  options: {
    permissions?: string[]
    availableTabs?: string[]
    summaryItems?: CompileContext['summary']
    tenantId?: string
    roleHash?: string
    featureFlags?: Record<string, boolean>
  } = {},
): RenderPlan {
  return compileRenderPlan(schema, {
    screenId: schema.id,
    schemaVersion: schema.schemaVersion,
    summary: {
      title: options.summaryItems?.title ?? schema.title,
      subtitle: options.summaryItems?.subtitle ?? schema.subtitle,
      availableTabs: options.availableTabs,
      summaryItems: options.summaryItems?.summaryItems ?? schema.summary,
      tabEndpoints: options.summaryItems?.tabEndpoints,
    },
    auth: {
      tenantId: options.tenantId,
      roleHash: options.roleHash,
      permissions: options.permissions ?? schema.permissions ?? [],
    },
    featureFlags: { flags: options.featureFlags },
  })
}

export function invalidateRenderPlanCache(cacheKey?: string): void {
  globalRenderPlanCache.invalidate(cacheKey)
}
