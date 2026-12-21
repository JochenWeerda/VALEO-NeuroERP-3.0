import { useFlowSpineCatalogRuntime, type FlowSpineCatalogState } from './useFlowSpineCatalogRuntime'
import { readCompleteList } from './list-client-source'
import type { ScreenMessage } from '../renderers/MessagePanelRenderer'
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueries, useQueryClient } from '@tanstack/react-query'
import type { ScreenDefinition, ScreenSummaryItem } from '../schema'
import type { RenderPlan } from '../render-plan/types'
import { compileRenderPlan } from '../render-plan/schema-compiler'
import { applyOverlay, hashOverlay, type ScreenOverlay } from '../render-plan/overlay'
import type { DataBindingPlan, LookupBinding, TableQueryState } from './types'
import { compileDataBindingPlan } from './compile-data-binding-plan'
import { applyClientTableQuery } from './client-table-query'
import { tableSourceRequest } from './table-source-request'
import { defaultTableQueryState, toQueryParams } from './table-query-state'
import { appendQueryParams } from './data-source-resolver'
import { apiClient } from '@/lib/api-client'
import { deleteUserOverlay, overlayKeys, saveUserOverlay, useUserScreenOverlay } from '@/lib/api/ux-overlays'

const SUMMARY_PLACEHOLDERS = [
  'entity_id',
  'customer_id',
  'contract_id',
  'order_id',
  'invoice_id',
]

function interpolateSummaryEndpoint(template: string, entityId: string): string {
  return SUMMARY_PLACEHOLDERS.reduce(
    (url, token) => url.replaceAll(`{${token}}`, encodeURIComponent(entityId)),
    template,
  )
}

function asSummaryItems(value: unknown): ScreenSummaryItem[] | undefined {
  if (!Array.isArray(value) || value.length === 0) return undefined
  return value.filter((item): item is ScreenSummaryItem =>
    Boolean(item && typeof item === 'object' && 'key' in item && 'label' in item),
  )
}

/** Fuellt offene Kopfkennzahlen aus dem Datensatz; ein vom Server gelieferter Wert bleibt. */
export function fillSummaryFromEntity(items: ScreenSummaryItem[], entity: Record<string, unknown> | undefined): ScreenSummaryItem[] {
  return items.map((item) => {
    const wert = entity?.[item.key]
    return item.value == null && ['string', 'number', 'boolean'].includes(typeof wert)
      ? { ...item, value: wert as string | number | boolean } : item
  })
}

function resolveSummaryItems(
  schemaItems: ScreenSummaryItem[] | undefined,
  payload: Record<string, unknown> | undefined,
  explicit?: ScreenSummaryItem[],
): ScreenSummaryItem[] | undefined {
  const fromPayload = asSummaryItems(payload?.summary_items)
  if (fromPayload) return fromPayload
  if (explicit?.length) return explicit
  if (!schemaItems?.length) return undefined
  const values = payload?.summary && typeof payload.summary === 'object'
    ? payload.summary as Record<string, unknown>
    : {}
  return schemaItems.map((item) => ({
    ...item,
    value: item.value ?? (values[item.key] as ScreenSummaryItem['value']) ?? null,
  }))
}

export interface UseUniversalMaskRuntimeOptions {
  screenId: string
  entityId?: string
  schema: ScreenDefinition | undefined
  tabEndpoints?: Record<string, string>
  availableTabs?: string[]
  summaryTitle?: string
  summarySubtitle?: string
  summaryItems?: ScreenSummaryItem[]
  permissions?: string[]
  tenantId?: string
  enabled?: boolean
  completeClientTables?: boolean
}

export interface UseUniversalMaskRuntimeResult {
  flowSpineCatalog: FlowSpineCatalogState
  messages: ScreenMessage[]
  plan: RenderPlan | undefined
  binding: DataBindingPlan | undefined
  entityData: Record<string, unknown>
  filteredTableRows: Record<string, Record<string, unknown>[]>
  tableRows: Record<string, Record<string, unknown>[]>
  tableTotals: Record<string, number>
  tableQueryStates: Record<string, TableQueryState>
  setTableQuery: (tableKey: string, patch: Partial<TableQueryState>) => void
  userOverlay: ScreenOverlay
  overlayInvalidPaths: string[]
  updateUserOverlay: (patch: ScreenOverlay) => Promise<void>
  resetUserOverlay: () => Promise<void>
  lookupBindings: Record<string, LookupBinding>
  isEntityLoading: boolean
  isTableLoading: boolean
  /** Tabellen, deren erste Antwort noch aussteht: leer heisst dort "noch nicht geladen", nicht "keine Eintraege". */
  loadingTables: string[]
  isOverlayLoading: boolean
  entityError: unknown
  refetch: () => Promise<void>
}

function hasContentChange(patch: Partial<TableQueryState>): boolean {
  return patch.sort !== undefined || patch.q !== undefined || patch.filterPlan !== undefined
}

function mergeOverlay(current: ScreenOverlay, patch: ScreenOverlay): ScreenOverlay {
  return {
    ...current,
    ...patch,
    tables: patch.tables
      ? Object.entries(patch.tables).reduce<Record<string, NonNullable<ScreenOverlay['tables']>[string]>>(
        (acc, [tableKey, tablePatch]) => {
          acc[tableKey] = {
            ...(current.tables?.[tableKey] ?? {}),
            ...tablePatch,
          }
          return acc
        },
        { ...(current.tables ?? {}) },
      )
      : current.tables,
  }
}

export function useUniversalMaskRuntime({
  screenId,
  entityId,
  schema,
  tabEndpoints,
  availableTabs,
  summaryTitle,
  summarySubtitle,
  summaryItems,
  permissions = [],
  tenantId,
  enabled = true,
  completeClientTables = false,
}: UseUniversalMaskRuntimeOptions): UseUniversalMaskRuntimeResult {
  const queryClient = useQueryClient()
  // These generated public schemas have no protected data. Authentication must
  // never trigger an overlay request before its verified session exists.
  const publicAuth = (screenId === 'auth/login' || screenId === 'auth/callback') && schema?.id === screenId
  const overlayQuery = useUserScreenOverlay(screenId, { enabled: enabled && Boolean(schema) && !publicAuth })
  const activeOverlay = useMemo(() => publicAuth ? {} : overlayQuery.data?.overlay ?? {}, [publicAuth, overlayQuery.data?.overlay])

  const summaryQuery = useQuery({
    queryKey: [screenId, entityId, 'screen-summary'],
    queryFn: async () => {
      const template = schema?.summaryEndpoint
      if (!template || !entityId) return {}
      const res = await apiClient.get<Record<string, unknown>>(interpolateSummaryEndpoint(template, entityId))
      return res.data ?? {}
    },
    enabled: enabled && !publicAuth && Boolean(entityId) && Boolean(schema?.summaryEndpoint),
    staleTime: 30_000,
  })

  const resolvedSummaryItems = useMemo(
    () => resolveSummaryItems(schema?.summary, summaryQuery.data, summaryItems),
    [schema?.summary, summaryQuery.data, summaryItems],
  )

  const summaryAvailableTabs = Array.isArray(summaryQuery.data?.available_tabs)
    ? summaryQuery.data.available_tabs.filter((tab): tab is string => typeof tab === 'string')
    : undefined

  const plan = useMemo<RenderPlan | undefined>(() => {
    if (!schema || !enabled) return undefined
    const compiled = compileRenderPlan(schema, {
      screenId,
      schemaVersion: schema.schemaVersion ?? 1,
      summary: {
        title: summaryTitle ?? (typeof summaryQuery.data?.title === 'string' ? summaryQuery.data.title : undefined),
        subtitle: summarySubtitle ?? (typeof summaryQuery.data?.subtitle === 'string' ? summaryQuery.data.subtitle : undefined),
        availableTabs: availableTabs ?? (summaryAvailableTabs && summaryAvailableTabs.length > 0 ? summaryAvailableTabs : undefined),
        summaryItems: resolvedSummaryItems,
        tabEndpoints,
      },
      auth: { permissions },
    })
    const applied = applyOverlay(compiled, activeOverlay)
    return {
      ...applied.plan,
      cacheKey: `${compiled.cacheKey}:overlay:${overlayQuery.data?.schema_version ?? schema.schemaVersion ?? 1}:${hashOverlay(activeOverlay)}`,
      overlayInvalidPaths: applied.invalidPaths.length > 0 ? applied.invalidPaths : applied.plan.overlayInvalidPaths,
    }
  }, [schema, screenId, enabled, summaryTitle, summarySubtitle, availableTabs, resolvedSummaryItems, tabEndpoints, permissions, activeOverlay, overlayQuery.data?.schema_version, summaryQuery.data])

  const saveOverlayMutation = useMutation({
    mutationFn: (overlay: ScreenOverlay) => saveUserOverlay(screenId, {
      schema_version: schema?.schemaVersion ?? 1,
      overlay,
    }),
    onSuccess: (data) => {
      queryClient.setQueryData(overlayKeys.screen(screenId), data)
    },
  })

  const resetOverlayMutation = useMutation({
    mutationFn: () => deleteUserOverlay(screenId),
    onSuccess: () => {
      queryClient.setQueryData(overlayKeys.screen(screenId), {
        screen_id: screenId,
        schema_version: schema?.schemaVersion ?? 1,
        overlay: {},
        updated_at: null,
      })
    },
  })

  async function updateUserOverlay(patch: ScreenOverlay): Promise<void> {
    if (publicAuth) throw new Error('Anmeldeansichten besitzen keine gespeicherten Benutzeranpassungen.')
    await saveOverlayMutation.mutateAsync(mergeOverlay(activeOverlay, patch))
  }

  async function resetUserOverlay(): Promise<void> {
    if (publicAuth) throw new Error('Anmeldeansichten besitzen keine gespeicherten Benutzeranpassungen.')
    await resetOverlayMutation.mutateAsync()
  }

  const flowSpineCatalog = useFlowSpineCatalogRuntime(Boolean(enabled && !publicAuth && plan?.flowSpineCatalog?.enabled), Boolean(plan?.flowSpineCatalog?.warmWorkspaces))

  const binding = useMemo<DataBindingPlan | undefined>(() => {
    if (!plan || publicAuth) return undefined
    return compileDataBindingPlan(plan, schema?.dataSources, tabEndpoints, entityId, tenantId, schema?.entityProjection)
  }, [plan, publicAuth, schema?.dataSources, schema?.entityProjection, tabEndpoints, entityId, tenantId])

  // Per-table query states
  const [tableQueryStates, setTableQueryStates] = useState<Record<string, TableQueryState>>({})

  const resolvedTableQueryStates = useMemo<Record<string, TableQueryState>>(() => {
    if (!binding) return {}
    const result: Record<string, TableQueryState> = {}
    for (const [tableKey, tb] of Object.entries(binding.tableBindings)) {
      const pageSize = plan?.tablesByKey[tableKey]?.pageSize ?? 25
      result[tableKey] = tableQueryStates[tableKey] ?? defaultTableQueryState(pageSize)
      if (tb.requiresServerQuery) {
        // ensure pageSize reflects plan
        result[tableKey] = { ...result[tableKey], pageSize }
      }
    }
    return result
  }, [binding, plan, tableQueryStates])

  function setTableQuery(tableKey: string, patch: Partial<TableQueryState>): void {
    setTableQueryStates((prev) => {
      const pageSize = plan?.tablesByKey[tableKey]?.pageSize ?? 25
      const current = prev[tableKey] ?? defaultTableQueryState(pageSize)
      return {
        ...prev,
        [tableKey]: {
          ...current,
          ...patch,
          page: patch.page ?? (hasContentChange(patch) ? 1 : current.page),
        },
      }
    })
  }

  // Entity query
  const entityQuery = useQuery({
    queryKey: [tenantId, screenId, entityId, 'entity'],
    queryFn: async () => {
      const ep = binding?.entityBinding.sharedEntityEndpoint ?? binding?.entityBinding.entityEndpoint
      if (!ep) return {}
      if (binding?.entityBinding.sharedEntityEndpoint) {
        const res = await apiClient.get<{ data: Record<string, unknown> }>(ep)
        return res.data.data
      }
      const res = await apiClient.get<Record<string, unknown>>(ep)
      return res.data
    },
    enabled: enabled && Boolean(binding?.entityBinding.entityEndpoint),
  })

  // Table queries — one per tableKey that has requiresServerQuery
  const tableEntries = useMemo(
    () => Object.entries(binding?.tableBindings ?? {}).filter(([, tb]) => tb.requiresServerQuery),
    [binding],
  )

  const tableResults = useQueries({
    queries: tableEntries.map(([tableKey, tb]) => ({
      queryKey: tb.clientQuery && (plan?.listExperience || completeClientTables)
        ? [tenantId, screenId, entityId, 'table', tableKey, { endpoint: tb.endpoint, sourceKey: tb.sourceKey, searchFields: plan?.listExperience?.searchFields, presets: resolvedTableQueryStates[tableKey]?.presetFilters, completeClientTables }]
        : tb.clientQuery && !tb.sourceKey
          ? [tenantId, screenId, entityId, 'table', tableKey]
          : [tenantId, screenId, entityId, 'table', tableKey, resolvedTableQueryStates[tableKey]],
      queryFn: async ({ signal }: { signal: AbortSignal }) => {
        if (tb.clientQuery && tb.sourceKey && (plan?.listExperience || completeClientTables)) {
          return readCompleteList(async (page) => {
            const state = { ...defaultTableQueryState(100), page, complete: page === 1, presetFilters: resolvedTableQueryStates[tableKey]?.presetFilters }
            const url = tableSourceRequest(screenId, entityId, tb, state)
            if (!url) throw new Error('Gemeinsame Listenquelle fehlt.')
            const result = await apiClient.get<{ data: { items: Record<string, unknown>[]; total: number } }>(url, { signal })
            return result.data.data
          }, signal)
        }
        const shared = tableSourceRequest(screenId, entityId, tb, resolvedTableQueryStates[tableKey] ?? defaultTableQueryState(25))
        if (shared) {
          const res = await apiClient.get<{ data: { items: Record<string, unknown>[]; total: number } }>(shared)
          return res.data.data
        }
        const params = tb.clientQuery
          ? { limit: String(tb.fetchLimit ?? 500) }
          : toQueryParams(resolvedTableQueryStates[tableKey] ?? defaultTableQueryState(25))
        const url = appendQueryParams(tb.endpoint, params)
        const res = await apiClient.get<{ items?: Record<string, unknown>[]; total?: number } | Record<string, unknown>[]>(url)
        return res.data
      },
      enabled: enabled && Boolean(tb.endpoint),
      staleTime: tb.staleTimeMs ?? 30_000,
    })),
  })

  const { tableRows, filteredTableRows, tableTotals } = useMemo(() => {
    const rows: Record<string, Record<string, unknown>[]> = {}
    const totals: Record<string, number> = {}
    const filtered: Record<string, Record<string, unknown>[]> = {}
    tableEntries.forEach(([tableKey, tb], i) => {
      const data = tableResults[i]?.data
      if (!data) return
      const loaded = Array.isArray(data)
        ? data as Record<string, unknown>[]
        : Array.isArray((data as { items?: unknown }).items) ? (data as { items: Record<string, unknown>[] }).items : undefined
      if (tb.clientQuery && (!tb.sourceKey || plan?.listExperience || completeClientTables) && loaded) {
        const state = resolvedTableQueryStates[tableKey] ?? defaultTableQueryState(25)
        const page = applyClientTableQuery(loaded, state, plan?.listExperience?.searchFields)
        rows[tableKey] = page.rows
        filtered[tableKey] = page.filteredRows
        totals[tableKey] = page.total
        return
      }
      if (loaded) { rows[tableKey] = loaded; filtered[tableKey] = loaded }
      if (!Array.isArray(data) && typeof (data as { total?: unknown }).total === 'number') {
        totals[tableKey] = (data as { total: number }).total
      }
    })
    return { tableRows: rows, filteredTableRows: filtered, tableTotals: totals }
  }, [tableEntries, tableResults, resolvedTableQueryStates, plan?.listExperience, completeClientTables])

  const messages: ScreenMessage[] = [
    ...(entityQuery.error ? [{
      key: 'entity',
      severity: 'error' as const,
      message: 'Vorgang konnte nicht geladen werden.',
    }] : []),
    ...tableEntries.flatMap(([key], index) => tableResults[index]?.error ? [{
      key: `table-${key}`, severity: 'error' as const,
      message: `Tabelle „${plan?.tablesByKey[key]?.label ?? key}“ konnte nicht geladen werden.${tableResults[index]?.data ? ' Angezeigte Daten sind möglicherweise veraltet.' : ''}`,
    }] : []),
  ]

  // Kopfkennzahlen ohne eigenen Summenweg kommen aus dem geladenen Datensatz (gleicher Schluessel), sonst stuende dort "–".
  const planMitKennzahlen = useMemo(
    () => plan && { ...plan, summaryItems: fillSummaryFromEntity(plan.summaryItems, entityQuery.data) },
    [plan, entityQuery.data],
  )

  return {
    flowSpineCatalog,
    messages,
    plan: planMitKennzahlen,
    binding,
    entityData: (entityQuery.data as Record<string, unknown>) ?? {},
    tableRows,
    filteredTableRows,
    tableTotals,
    tableQueryStates: resolvedTableQueryStates,
    setTableQuery,
    userOverlay: activeOverlay,
    overlayInvalidPaths: plan?.overlayInvalidPaths ?? [],
    updateUserOverlay,
    resetUserOverlay,
    lookupBindings: binding?.lookupBindings ?? {},
    isEntityLoading: entityQuery.isLoading,
    isTableLoading: tableResults.some(result => result.isLoading),
    loadingTables: tableEntries.filter((_, i) => tableResults[i]?.isLoading).map(([key]) => key),
    isOverlayLoading: overlayQuery.isLoading,
    entityError: entityQuery.error,
    refetch: async () => {
      await Promise.all([
        entityQuery.refetch(),
        overlayQuery.refetch(),
        summaryQuery.refetch(),
        ...tableResults.map((result) => result.refetch()),
      ])
    },
  }
}
