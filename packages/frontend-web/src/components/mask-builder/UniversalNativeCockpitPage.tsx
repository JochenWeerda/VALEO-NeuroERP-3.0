import { useEffect, useRef, useState } from 'react'
import { NativeSelect } from '@/components/ui/native-select'
import { AlertCircle } from 'lucide-react'
import { useSearchParams } from '@/app/routing/typed-router'
import { readWorkflowEntryContext } from '@/components/workflow/WorkflowEntryBanner'
import { WorkflowProcessBand } from '@/components/workflow/WorkflowProcessBand'
import type { RenderPlan } from './render-plan/types'
import { evaluateListExperience, formatListAggregate, selectListRoleFocus, focusListInsights } from './runtime/list-experience'
import { UniversalMaskRenderer } from './UniversalMaskRenderer'
import { useUniversalMaskRuntime } from './runtime/useUniversalMaskRuntime'
import { useScreenDefinition } from '@/lib/api/masks'
import { useScreenPermissions } from './runtime/screen-permissions'
import { urlFilterPlan } from './runtime/list-url-filters'
import type { ListExperience } from './schema'
import type { FilterPlan, TableQueryState } from './runtime/types'

function ListWorkflowBand(): JSX.Element | null {
  const [searchParams] = useSearchParams()
  const context = readWorkflowEntryContext(searchParams)
  return context ? <WorkflowProcessBand context={context} /> : null
}

/** Uebernimmt deklarierte Filter aus der Adresszeile einmal je Adresse; ein entfernter Chip bleibt entfernt. */
function ListUrlFilters({ filters, current, apply }: {
  filters: ListExperience['urlFilters']
  current: FilterPlan | undefined
  apply: (patch: Partial<TableQueryState>) => void
}): null {
  const [searchParams] = useSearchParams()
  const query = searchParams.toString()
  const applied = useRef<string | null>(null)
  const latest = useRef({ current, apply })
  latest.current = { current, apply }
  useEffect(() => {
    if (applied.current === query) return
    applied.current = query
    const { current: plan, apply: setQuery } = latest.current
    setQuery({ page: 1, filterPlan: urlFilterPlan(filters, new URLSearchParams(query), plan) })
  }, [query, filters])
  return null
}

/**
 * UniversalNativeCockpitPage (UIX-061): rendert einen cockpit-Workspace als
 * rollenbasierte Startseite. Kein Entity — die Seite kompiliert die
 * ScreenDefinition ueber den zentralen UniversalMaskRuntime zu einem RenderPlan
 * (KPI-Summary + Kachel-Grid) und navigiert ueber die Kacheln in die jeweiligen
 * Prozessmasken. Damit gelten Overlays, Berechtigungen und Compiler-Gates auch
 * fuer Cockpits und nicht nur fuer Objektmasken.
 */
export function UniversalNativeCockpitPage({
  screenId,
  testId,
  onAction,
  onRowSelect,
  onListData,
  permissions,
}: {
  screenId: string
  testId?: string
  onAction?: (_actionKey: string, _payload: Record<string, unknown>) => void | Promise<void>
  onRowSelect?: (row: Record<string, unknown>) => void
  onListData?: (rows: Record<string, unknown>[], plan: RenderPlan) => void
  permissions?: string[]
}): JSX.Element {
  const schemaQuery = useScreenDefinition(screenId)
  // Ohne ausdrueckliche Rechte gelten die des Benutzers; eine leere Liste blendete jede rechtegebundene Aktion aus.
  const benutzerRechte = useScreenPermissions(schemaQuery.data)
  const runtime = useUniversalMaskRuntime({
    screenId,
    schema: schemaQuery.data,
    enabled: Boolean(schemaQuery.data),
    permissions: permissions ?? benutzerRechte,
  })
  const plan = runtime.plan
  const firstKey = plan ? Object.keys(plan.tablesByKey)[0] : undefined
  const firstRows = firstKey && plan?.listExperience ? runtime.filteredTableRows[firstKey] : undefined
  useEffect(() => {
    if (plan && onListData) onListData(firstRows ?? [], plan)
  }, [plan, firstRows, onListData])
  const experience = plan?.listExperience
  // localEffect "refresh": Neu laden ohne Serverwirkung, generisch fuer jede Cockpit-Maske; alles andere geht an die Seite.
  const neuLaden = new Set((schemaQuery.data?.actions ?? []).filter(a => a.localEffect === 'refresh').map(a => a.key))
  const handleAction = (key: string, payload: Record<string, unknown>): void | Promise<void> => {
    if (neuLaden.has(key)) { void runtime.refetch(); return }
    return onAction?.(key, payload)
  }
  const [focusSelection, setFocusSelection] = useState<{ screen: string; key: string } | null>(null)
  const selectedFocusKey = focusSelection?.screen === screenId ? focusSelection.key : undefined
  let result: ReturnType<typeof evaluateListExperience> | undefined
  let aggregateError = false
  try { result = experience && firstRows ? evaluateListExperience(experience, firstRows) : undefined } catch { aggregateError = true }

  const focus = experience ? selectListRoleFocus(experience, selectedFocusKey) : undefined
  const insights = experience && result ? focusListInsights(experience, result.insights, selectedFocusKey) : []

  if (schemaQuery.isLoading) {
    return (
      <div className="px-4 py-3 text-sm text-muted-foreground md:px-8" data-testid={`${testId ?? 'cockpit'}-loading`}>
        Workspace wird geladen…
      </div>
    )
  }

  if (schemaQuery.error || !plan) {
    return (
      <div
        className="flex items-start gap-2 px-4 py-3 text-sm text-destructive md:px-8"
        role="alert"
        data-testid={`${testId ?? 'cockpit'}-error`}
      >
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
        <span>Workspace konnte nicht geladen werden.</span>
      </div>
    )
  }

  return (
    <div data-testid={testId ?? `native-cockpit-${screenId.replace('/', '-')}`} data-runtime="native-cockpit">
      {experience?.workflowResume && <ListWorkflowBand />}
      {firstKey && Boolean(experience?.urlFilters?.length) && <ListUrlFilters filters={experience?.urlFilters}
        current={runtime.tableQueryStates[firstKey]?.filterPlan}
        apply={patch => runtime.setTableQuery(firstKey, patch)} />}
      {firstKey && Boolean(experience?.presets?.length) && <section aria-label="Listenfilter" className="grid gap-3 px-4 py-3 sm:grid-cols-2 xl:grid-cols-4">
        {experience?.presets?.map(preset => <label key={preset.key} className="space-y-1 text-sm text-foreground">
          <span>{preset.label}</span>
          <NativeSelect ariaLabel={preset.label} options={preset.options}
            value={runtime.tableQueryStates[firstKey]?.presetFilters?.[preset.key] ?? 'all'}
            onValueChange={value => runtime.setTableQuery(firstKey, {page: 1, presetFilters: {
              ...runtime.tableQueryStates[firstKey]?.presetFilters, [preset.key]: value,
            }})} />
        </label>)}
      </section>}
      {experience?.roleFocus && <section aria-label="Arbeitsfokus" className="space-y-2 px-4 py-3">
        <label className="text-sm text-foreground">Arbeitsfokus
          <NativeSelect ariaLabel="Arbeitsfokus" options={experience.roleFocus.options.map(option => ({ value: option.key, label: option.label }))}
            value={focus?.key ?? 'all'} onValueChange={key => setFocusSelection({ screen: screenId, key })} />
        </label>
        {focus?.description && <p className="text-sm text-muted-foreground">{focus.description}</p>}
      </section>}
      <UniversalMaskRenderer
        plan={plan}
        flowSpineCatalog={runtime.flowSpineCatalog}
        data={runtime.entityData}
        tables={runtime.tableRows}
          messages={runtime.messages}
          onRetry={() => { void runtime.refetch() }}
        tableQueryStates={runtime.tableQueryStates}
        tableTotals={runtime.tableTotals}
        loadingTables={runtime.loadingTables}
        onTableQueryChange={runtime.setTableQuery}
        onOverlayChange={runtime.updateUserOverlay}
        onOverlayReset={runtime.resetUserOverlay}
        lookupBindings={runtime.lookupBindings}
        onAction={onAction || neuLaden.size ? handleAction : undefined}
        onRowSelect={onRowSelect}
      />
      {aggregateError && <p role="alert">Listenkennzahlen konnten nicht sicher berechnet werden. Bitte Währung und Datenbasis prüfen.</p>}
      {experience && result && <section aria-label="Listenübersicht" className="space-y-2 px-4 py-3">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-2 md:grid-cols-3 xl:grid-cols-6">{experience.aggregates.map(a => <div key={a.key}><dt className="text-sm text-muted-foreground">{a.label}</dt><dd className="font-semibold">{formatListAggregate(a, result.counts[a.key], result.currencies?.[a.key])}</dd></div>)}</dl>
        {result.notice && <p role="status">{result.notice}</p>}
        {insights.length > 0 && <dl className="grid gap-x-6 gap-y-2 md:grid-cols-2 xl:grid-cols-3">{insights.map(line => <div key={line.key ?? line.label}><dt className="font-medium">{line.label}</dt><dd>{line.text}</dd></div>)}</dl>}
      </section>}
    </div>
  )
}
