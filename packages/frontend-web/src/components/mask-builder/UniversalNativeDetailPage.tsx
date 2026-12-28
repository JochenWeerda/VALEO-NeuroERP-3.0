import { printTable } from '@/lib/export-utils'
import { prefillDeclaredInputs } from './runtime/resource-response-adapter'
import { readDownload, saveReadDownload } from './runtime/read-download'
import { waehle } from './runtime/waehlen'
/**
 * Generic page wrapper for native ScreenDefinitions (temporary=False).
 * Replaces legacy handcrafted detail pages when a non-temporary SD is available.
 *
 * Dialog flow:
 *  1. Action triggered → check requiresConfirmation → ConfirmationDialog
 *  2. After confirm → if dangerLevel >= moderate and commandEndpoint exists → dryRun call → PreviewDialog
 *  3. After preview → if auditReasonRequired → AuditReasonDialog
 *  4. Execute with collected auditReason
 */

import { useNavigate } from '@tanstack/react-router'
import { ArrowLeft, AlertCircle, AlertTriangle, ShieldAlert } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { UniversalMaskRenderer } from './UniversalMaskRenderer'
import { useHumanActionDispatch } from './runtime/useActionRuntime'
import { useUniversalMaskRuntime } from './runtime/useUniversalMaskRuntime'
import { UniversalNativeCreatePage } from './UniversalNativeCreatePage'
import { useScreenPermissions } from './runtime/screen-permissions'
import { actionIsEnabled } from './governance/screen-context'
import { nativeDetailLoadState } from '@/components/mask-builder/native-detail-load-state'
import { resolveNavigationRoute } from '@/components/mask-builder/runtime/navigation-route'
import { useMaskPilotState } from '@/features/mask-pilot/use-mask-pilot-state'
import { apiClient, getAxiosErrorMessage } from '@/lib/api-client'
import { useScreenDefinition } from '@/lib/api/masks'
import type { ScreenActionDefinition, ScreenDefinition, ScreenTableDefinition } from './schema'
import { useToast } from '@/hooks/use-toast'
import type { ActionResult } from '@/components/mask-builder/runtime/useActionRuntime'
import { ActionInputDialog } from '@/components/mask-builder/renderers/ActionInputDialog'
import { BezugsKontext } from '@/components/mask-builder/runtime/BezugsKontext'
import { docflowEditInput, isDocflowEdit } from './runtime/docflow-edit-input'
import { docflowKorrekturInput, isDocflowKorrektur } from './runtime/docflow-korrektur-input'
import { docflowConvertInput, docflowConversionOptionsUrl, isDocflowConvert } from './runtime/docflow-convert-input'

interface UniversalNativeDetailPageProps {
  screenId: string
  entityId: string | undefined
  testId?: string
  requestedSectionKey?: string
}

interface PendingAction {
  actionKey: string
  payload: Record<string, unknown>
  label: string
  dangerLevel: string
  requiresConfirmation: boolean
  auditReasonRequired: boolean
  hasDryRun: boolean
  expectedVersion?: number
  approvalId?: string
  bindingSnapshot?: string
  /** Zeilenaktion: Kennung der Zeile, an die das Kommando geht (statt der Seite). */
  targetId?: string
}

type RowActionDefinition = NonNullable<ScreenTableDefinition['rowActions']>[number]

/** Zeilenaktionen aller Register der Definition (Kopfaktionen haben Vorrang, siehe ``handleAction``). */
function rowActionsOf(definition: ScreenDefinition | undefined): RowActionDefinition[] {
  const tables = [...(definition?.tables ?? []), ...(definition?.tabs ?? []).flatMap(tab => tab.tables ?? [])]
  return tables.flatMap(table => table.rowActions ?? [])
}

/** Deklarierte Eingaben der Zeilenaktion, vorbelegt aus der Zeile (wie in der Liste); nie die ganze Zeile. */
function rowInputs(action: RowActionDefinition, row: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries((action.inputFields ?? [])
    .filter(field => row[field.key] !== undefined && row[field.key] !== null)
    .map(field => [field.key, row[field.key]]))
}

interface ProposedChange {
  field?: string
  from?: unknown
  to?: unknown
  description?: string
  [key: string]: unknown
}

function renderProposedChange(change: unknown, index: number): string {
  if (typeof change === 'string') return change
  if (typeof change !== 'object' || change === null) return String(change)
  const c = change as ProposedChange
  if (typeof c.description === 'string') return c.description
  if (c.field !== undefined && c.from !== undefined && c.to !== undefined) {
    const label = String(c.field).replace(/_/g, ' ')
    const capitalized = label.charAt(0).toUpperCase() + label.slice(1)
    return `${capitalized} wird von „${String(c.from)}" auf „${String(c.to)}" geändert.`
  }
  if (c.field !== undefined && c.to !== undefined) {
    const label = String(c.field).replace(/_/g, ' ')
    const capitalized = label.charAt(0).toUpperCase() + label.slice(1)
    return `${capitalized} wird auf „${String(c.to)}" gesetzt.`
  }
  const entries = Object.entries(c).slice(0, 3).map(([k, v]) => `${k}: ${String(v)}`)
  return entries.join(', ') || `Änderung ${index + 1}`
}

const MODERATE_OR_ABOVE = new Set(['moderate', 'high', 'critical'])

/** Partner des offenen Datensatzes (Belegkopf ``partner_id``) fuer die Vorbelegung in Eingabedialogen. */
function bezugsPartner(entity: unknown): string | undefined {
  const wert = (entity as Record<string, unknown> | null | undefined)?.partner_id
  return typeof wert === 'string' && wert ? wert : undefined
}

export function UniversalNativeDetailPage(props: UniversalNativeDetailPageProps): JSX.Element {
  if (props.entityId === 'new' || props.entityId === 'neu') {
    return <UniversalNativeCreatePage screenId={props.screenId} testId={props.testId} />
  }
  return <NativeExistingDetailPage {...props} />
}

function NativeExistingDetailPage({
  screenId,
  entityId,
  testId,
  requestedSectionKey,
}: UniversalNativeDetailPageProps): JSX.Element {
  const { onTabChange } = useMaskPilotState()
  const navigate = useNavigate()
  const { toast } = useToast()
  const schemaQuery = useScreenDefinition(screenId, { enabled: Boolean(entityId) })
  const [actionError, setActionError] = useState<string | null>(null)
  const [validationErrors, setValidationErrors] = useState<{ field?: string; message: string }[]>([])

  // Multi-step dialog state
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null)
  const [stage, setStage] = useState<'input' | 'confirm' | 'preview' | 'audit' | null>(null)
  const [dryRunResult, setDryRunResult] = useState<ActionResult | null>(null)
  const [auditReason, setAuditReason] = useState('')
  const inputLoadRef = useRef(false)
  const inputContextRef = useRef('')
  inputContextRef.current = `${screenId}:${entityId}`
  useEffect(() => {
    setPendingAction(null)
    setStage(null)
  }, [screenId, entityId])
  useEffect(() => () => { inputContextRef.current = '' }, [])

  const permissions = useScreenPermissions(schemaQuery.data)
  const runtime = useUniversalMaskRuntime({
    screenId,
    entityId,
    schema: schemaQuery.data,
    permissions,
    enabled: Boolean(entityId) && schemaQuery.data?.adapter?.temporary === false,
  })
  const trackedRecentKey = useRef<string | null>(null)

  useEffect(() => {
    // Vor dem Laden ist entityData ein leeres Objekt: erst mit dem Datensatz melden, sonst fehlen Nummer und Partner.
    if (!entityId || !schemaQuery.data || Object.keys(runtime.entityData ?? {}).length === 0) return
    const key = `${screenId}:${entityId}`
    if (trackedRecentKey.current === key) return
    const entity = runtime.entityData as Record<string, unknown>
    const documentNumber = String(
      entity.document_number ?? entity.beleg_nr ?? entity.number ?? entity.nr ?? entity.belegnummer ?? entityId,
    )
    const partnerName = entity.partner_name ?? entity.customer_name ?? entity.supplier_name ?? entity.name
    trackedRecentKey.current = key
    void apiClient.post('/api/v1/recent-documents/touch', {
      screen_id: screenId,
      document_id: entityId,
      document_type: schemaQuery.data.title,
      document_number: documentNumber,
      partner_id: entity.partner_id ?? entity.customer_id ?? entity.supplier_id,
      partner_name: partnerName == null ? undefined : String(partnerName),
      title: `${schemaQuery.data.title} ${documentNumber}`,
      route: `${window.location.pathname}${window.location.search}`,
    }).catch(() => {
      trackedRecentKey.current = null
    })
  }, [entityId, runtime.entityData, schemaQuery.data, screenId])
  const rowActions = rowActionsOf(schemaQuery.data)
  const headerActionKeys = new Set((schemaQuery.data?.actions ?? []).map(action => action.key))
  const findRowAction = (key: string): RowActionDefinition | undefined =>
    headerActionKeys.has(key) ? undefined : rowActions.find(action => action.key === key)
  const actionRuntime = useHumanActionDispatch([
    ...(schemaQuery.data?.actions ?? []),
    ...rowActions.filter(action => !headerActionKeys.has(action.key)) as ScreenActionDefinition[],
  ], {
    screenId,
    entityId,
    permissions,
    entityData: runtime.entityData,
  })

  function actionIsAvailable(actionKey: string): boolean {
    const rowAction = findRowAction(actionKey)
    if (rowAction) {
      return Boolean(!runtime.isEntityLoading && !runtime.entityError
        && (!rowAction.permission || permissions.includes(rowAction.permission)))
    }
    const action = schemaQuery.data?.actions?.find(candidate => candidate.key === actionKey)
    return Boolean(!runtime.isEntityLoading && !runtime.entityError && action && (!action.permission || permissions.includes(action.permission))
      && actionIsEnabled(action, runtime.entityData))
  }

  function reportUnavailableAction(): void {
    const reason = runtime.entityData.aktionshinweis
    setActionError(typeof reason === 'string' && reason ? reason : 'Diese Aktion ist im aktuellen Belegzustand gesperrt.')
    setValidationErrors([])
  }

  // --- Worker: final execute (no UI state ownership) ---
  async function doExecute(pending: PendingAction, reason?: string): Promise<void> {
    const context = inputContextRef.current
    const { actionKey, payload, expectedVersion, approvalId, bindingSnapshot, targetId } = pending
    if (!actionIsAvailable(actionKey)) {
      reportUnavailableAction()
      return
    }
    const result = await actionRuntime.executeAction({
      actionKey,
      entityId: targetId ?? entityId,
      payload,
      mode: 'execute',
      auditReason: reason,
      expectedVersion,
      approvalId,
      bindingSnapshot,
    })
    if (inputContextRef.current !== context) return
    if (!result.success) {
      const errs = result.validationErrors ?? []
      if (errs.length > 0) {
        setValidationErrors(errs)
        setActionError(null)
      } else {
        setActionError(result.error ?? `Aktion "${actionKey}" fehlgeschlagen.`)
        setValidationErrors([])
      }
      if (isDocflowEdit(schemaQuery.data?.actions?.find(action => action.key === actionKey)) ||
        isDocflowKorrektur(schemaQuery.data?.actions?.find(action => action.key === actionKey)) ||
        isDocflowConvert(schemaQuery.data?.actions?.find(action => action.key === actionKey))) {
        setPendingAction(pending)
        setStage('input')
      }
      return
    }
    setActionError(null)
    setValidationErrors([])
    const label = schemaQuery.data?.actions?.find((a: { key: string }) => a.key === actionKey)?.label ?? pending.label
    toast({ title: `${label} erfolgreich`, description: result.summary })
    waehle(result.waehlUri)
    const action = schemaQuery.data?.actions?.find(candidate => candidate.key === actionKey)
    if (action?.download && action.commandEndpoint) {
      try {
        saveReadDownload(await readDownload(action, {}, entityId))
      } catch (error) {
        setActionError(error instanceof Error ? error.message : 'Der Download ist fehlgeschlagen.')
      }
      return
    }
    // Folgeobjekt oeffnen: die Ressource des Adapters oder die erste betroffene ID ausser dem eigenen Objekt
    // (Lead -> Angebotsentwurf, 28.12.2026).
    const folgeId = action?.resultNavigationRoute?.includes('{result_id}')
      ? result.resourceId ?? result.affectedIds?.find(id => id !== entityId)
      : undefined
    if (action?.resultNavigationRoute && folgeId) {
      void navigate({ to: action.resultNavigationRoute.replace('{result_id}', encodeURIComponent(folgeId)) as never })
      return
    }
    if (action?.responseAdapter === 'resource.v1' && action.method === 'DELETE' &&
        ((screenId === 'crm/campaign' && action.resultNavigationRoute === '/crm/campaigns') ||
         (screenId === 'crm/campaign-template' && action.resultNavigationRoute === '/crm/campaign-templates') ||
         (screenId === 'crm/segment' && action.resultNavigationRoute === '/crm/segments'))) {
      void navigate({ to: action.resultNavigationRoute as never })
      return
    }
    await runtime.refetch()
  }

  // --- Handler: called by UniversalMaskRenderer ---
  async function handleAction(actionKey: string, payload: Record<string, unknown>): Promise<void> {
    if (inputLoadRef.current) return
    setActionError(null)
    setValidationErrors([])
    if (!actionIsAvailable(actionKey)) {
      reportUnavailableAction()
      return
    }
    const rowAction = findRowAction(actionKey)
    if (rowAction) {
      await handleRowAction(rowAction, payload)
      return
    }
    const actionDef = schemaQuery.data?.actions?.find((a) => a.key === actionKey)
    if (screenId === 'fuhrpark/fahrzeug-stamm' && actionDef?.localEffect === 'print' && !actionDef.commandEndpoint) {
      const { id, kennzeichen, marke, typ, status, kilometerstand } = runtime.entityData
      if (!entityId || id !== entityId || typeof kennzeichen !== 'string' || !kennzeichen.trim()) {
        setActionError('Zum Drucken muss eine gespeicherte Fahrzeugakte geöffnet sein.')
        return
      }
      printTable([{ kennzeichen, marke, typ, status, kilometerstand }], 'Fahrzeugakte', [
        { key: 'kennzeichen', label: 'Kennzeichen' }, { key: 'marke', label: 'Marke' },
        { key: 'typ', label: 'Typ' }, { key: 'status', label: 'Status' },
        { key: 'kilometerstand', label: 'Kilometerstand' },
      ])
      return
    }
    // Lese-Download der Objektseite ohne Kommando: kein Pending-Zustand. Mit Kommando (Belegdruck mit Druckvermerk)
    // laeuft der normale Aktionsweg und der Download folgt dem Erfolg.
    if (actionDef?.download && !actionDef.commandEndpoint && !actionDef.inputFields?.length) {
      try {
        saveReadDownload(await readDownload(actionDef, {}, entityId))
      } catch (error) {
        setActionError(error instanceof Error ? error.message : 'Der Download ist fehlgeschlagen.')
      }
      return
    }
    const routeTemplate = actionDef?.navigationRoute
    if (routeTemplate) {
      const entity = (runtime.entityData ?? {}) as Record<string, unknown>
      const partnerText = (value: unknown) => {
        if (value == null) return undefined
        const text = String(value).trim()
        return text || undefined
      }
      const route = resolveNavigationRoute(routeTemplate, {
        entityId,
        businessPartnerId: partnerText(payload.business_partner_id) ?? partnerText(entity.business_partner_id),
        entity,
      })
      if (!route) {
        setActionError('Zur Pflege fehlt die Partnerkennung.')
        return
      }
      void navigate({ to: route as never })
      return
    }
    const hasDryRun = Boolean(
      actionDef?.commandEndpoint &&
      actionDef.responseAdapter !== 'resource.v1' &&
      !actionDef?.stubReason &&
      (actionDef.commandBinding ? actionDef.commandBinding.preview : MODERATE_OR_ABOVE.has(actionDef?.dangerLevel ?? 'safe')),
    )
    const serverActions = runtime.entityData.aktionen as { key: string; approval_id?: string }[] | undefined
    const approvalId = serverActions?.find(action => action.key === (actionDef?.commandBinding?.stateAction ?? actionKey))?.approval_id
    const pending: PendingAction = {
      actionKey,
      // Renderer payload is document context; bound commands collect only declared inputs.
      payload: actionDef?.commandBinding ? {} : payload,
      label: actionDef?.label ?? actionKey,
      dangerLevel: actionDef?.dangerLevel ?? 'safe',
      requiresConfirmation: actionDef?.requiresConfirmation ?? false,
      auditReasonRequired: actionDef?.auditReasonRequired ?? false,
      hasDryRun,
      expectedVersion: typeof runtime.entityData.version === 'number' ? runtime.entityData.version : undefined,
      approvalId,
      bindingSnapshot: actionDef?.commandBinding ? JSON.stringify(actionDef.commandBinding) : undefined,
    }

    // Deklarierte Eingaben zuerst (Screen Definition -> ActionInputDialog).
    if (actionDef?.inputFields?.length) {
      pending.payload = prefillDeclaredInputs(actionDef, runtime.entityData, pending.payload)
      if (isDocflowEdit(actionDef) || isDocflowKorrektur(actionDef) || isDocflowConvert(actionDef)) {
        if (!entityId || (isDocflowEdit(actionDef) || isDocflowKorrektur(actionDef)) && !permissions.includes('belege.preise')) {
          reportUnavailableAction()
          return
        }
        const context = inputContextRef.current
        inputLoadRef.current = true
        try {
          const response = await apiClient.get<unknown>(isDocflowConvert(actionDef)
            ? docflowConversionOptionsUrl(actionDef, entityId) : `/api/v1/docflow/${encodeURIComponent(entityId)}`)
          if (inputContextRef.current !== context) return
          pending.payload = isDocflowKorrektur(actionDef)
            ? docflowKorrekturInput(actionDef, response.data, entityId, pending.expectedVersion)
            : (isDocflowConvert(actionDef) ? docflowConvertInput : docflowEditInput)(actionDef, response.data, entityId,
              pending.expectedVersion, schemaQuery.data?.documentVariant?.variantId ?? runtime.entityData.belegart)
        } catch (error) {
          if (inputContextRef.current === context) setActionError(getAxiosErrorMessage(error))
          return
        } finally {
          inputLoadRef.current = false
        }
      }
      setPendingAction(pending)
      setStage('input')
      return
    }
    await advanceFromInput(pending)
  }

  // --- Zeilenaktion eines Registers: Ziel ist die Zeile, nicht die Seite ---
  async function handleRowAction(rowAction: RowActionDefinition, row: Record<string, unknown>): Promise<void> {
    const rowId = typeof row.id === 'string' || typeof row.id === 'number' ? String(row.id) : ''
    if (!rowId) {
      setActionError('Zur Zeile fehlt die Kennung.')
      return
    }
    // Lese-Download der Zeile (z. B. Unterlage ansehen): kein Pending-Zustand, kein Kommando.
    if (rowAction.download && !rowAction.commandEndpoint) {
      try {
        saveReadDownload(await readDownload(rowAction as ScreenActionDefinition, {}, rowId))
      } catch (error) {
        setActionError(error instanceof Error ? error.message : 'Der Download ist fehlgeschlagen.')
      }
      return
    }
    if (!rowAction.commandEndpoint || rowAction.inputFlow || rowAction.navigationRoute || rowAction.localRowPatch) {
      reportUnavailableAction()
      return
    }
    const pending: PendingAction = {
      actionKey: rowAction.key,
      payload: rowInputs(rowAction, row),
      label: rowAction.label,
      dangerLevel: rowAction.dangerLevel ?? 'safe',
      requiresConfirmation: rowAction.requiresConfirmation ?? false,
      auditReasonRequired: rowAction.auditReasonRequired ?? false,
      // Zeilenkommandos haben keinen Vorschauvertrag; Bestaetigung und Pflichtgrund sichern sie ab.
      hasDryRun: false,
      targetId: rowId,
    }
    if (rowAction.inputFields?.length) {
      setPendingAction(pending)
      setStage('input')
      return
    }
    await advanceFromInput(pending)
  }

  // --- Step 0: after ActionInputDialog (or directly, without inputs) ---
  async function advanceFromInput(pending: PendingAction): Promise<void> {
    if (pending.requiresConfirmation) {
      setPendingAction(pending)
      setStage('confirm')
      return
    }
    await advanceFromConfirm(pending)
  }

  // --- Step 1: after ConfirmationDialog ---
  async function advanceFromConfirm(pending: PendingAction): Promise<void> {
    if (pending.hasDryRun) {
      const result = await actionRuntime.executeAction({
        actionKey: pending.actionKey,
        entityId,
        payload: pending.payload,
        mode: 'dryRun',
        expectedVersion: pending.expectedVersion,
        bindingSnapshot: pending.bindingSnapshot,
      })
      // ADR-088: ohne Vorschauvertrag weiter wie eine Aktion ohne Vorschau (Bestaetigung liegt schon vor).
      if (!result.success && result.previewUnsupported) {
        await advanceFromPreview(pending)
        return
      }
      if (!result.success) {
        const conversion = isDocflowConvert(schemaQuery.data?.actions?.find(action => action.key === pending.actionKey))
        setStage(conversion ? 'input' : null)
        setPendingAction(conversion ? pending : null)
        setActionError(result.error ?? 'Die Vorschau ist fehlgeschlagen. Keine Ausfuehrung.')
        setValidationErrors(result.validationErrors ?? [])
        return
      }
      if (result.proposedChanges && result.proposedChanges.length > 0) {
        setDryRunResult(result)
        setPendingAction(pending)
        setStage('preview')
        return
      }
    }
    await advanceFromPreview(pending)
  }

  // --- Step 2: after PreviewDialog ---
  async function advanceFromPreview(pending: PendingAction): Promise<void> {
    if (pending.auditReasonRequired) {
      setAuditReason('')
      setPendingAction(pending)
      setStage('audit')
      return
    }
    closeDialogs()
    await doExecute(pending)
  }

  // --- Step 3: after AuditReasonDialog ---
  async function advanceFromAudit(): Promise<void> {
    if (!pendingAction) return
    const pending = pendingAction
    const reason = auditReason
    closeDialogs()
    await doExecute(pending, reason)
  }

  function closeDialogs(): void {
    setPendingAction(null)
    setStage(null)
    setDryRunResult(null)
    setAuditReason('')
  }

  function resetDialogs(): void {
    closeDialogs()
    setActionError(null)
    setValidationErrors([])
  }

  const loadState = nativeDetailLoadState({
    entityId,
    schemaError: schemaQuery.error,
    entityError: runtime.entityError,
    entityLoading: runtime.isEntityLoading,
    hasPlan: Boolean(runtime.plan),
    schemaFetching: schemaQuery.isFetching,
    hasSchema: Boolean(schemaQuery.data),
  })

  if (loadState === 'empty') {
    return (
      <div className="flex flex-col items-center justify-center gap-4 p-12 text-center">
        <AlertCircle className="h-10 w-10 text-muted-foreground" />
        <div>
          <p className="text-lg font-medium">Kein Datensatz ausgewählt</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Bitte wählen Sie einen Eintrag aus der Liste aus, um die Details anzuzeigen.
          </p>
        </div>
        <Button variant="outline" onClick={() => void navigate({ to: -1 as never })}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Zurück zur Liste
        </Button>
      </div>
    )
  }

  if (loadState === 'error') {
    const errMsg = getAxiosErrorMessage(schemaQuery.error ?? runtime.entityError)
    const isNotFound =
      errMsg?.includes('404') ||
      errMsg?.toLowerCase().includes('not found') ||
      errMsg?.toLowerCase().includes('valid uuid') ||
      errMsg?.toLowerCase().includes('uuid_parsing')
    return (
      <div className="flex flex-col items-center justify-center gap-4 p-12 text-center">
        <AlertCircle className="h-10 w-10 text-destructive" />
        <div>
          <p className="text-lg font-medium">
            {isNotFound ? 'Datensatz nicht gefunden' : 'Fehler beim Laden'}
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            {isNotFound
              ? 'Der angeforderte Datensatz existiert nicht oder wurde gelöscht.'
              : (errMsg || 'Die Maske konnte nicht geladen werden. Prüfen Sie, ob das Backend läuft.')}
          </p>
        </div>
        <div className="flex flex-wrap justify-center gap-2">
          <Button
            variant="outline"
            onClick={() => {
              void schemaQuery.refetch()
              void runtime.refetch()
            }}
          >
            Erneut versuchen
          </Button>
          <Button variant="outline" onClick={() => void navigate({ to: -1 as never })}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Zurück
          </Button>
        </div>
      </div>
    )
  }

  if (loadState === 'loading' || !runtime.plan) {
    return (
      <div className="border-b bg-muted/30 px-4 py-2 text-sm text-muted-foreground md:px-8">
        Wird geladen…
      </div>
    )
  }

  return (
    <>
      <div data-testid={testId ?? `native-detail-${screenId.replace('/', '-')}`} data-runtime="native">
        {runtime.isEntityLoading && (
          <div className="border-b bg-muted/30 px-4 py-2 text-sm text-muted-foreground md:px-8">
            Daten werden geladen…
          </div>
        )}
        {actionRuntime.loadingActionKey && (
          <div className="border-b bg-muted/30 px-4 py-2 text-sm text-muted-foreground md:px-8">
            Aktion wird ausgefuehrt...
          </div>
        )}
        <UniversalMaskRenderer
          plan={runtime.plan}
          allowedPermissions={permissions}
          screenContext={{
            data: runtime.entityData,
            permissions: { granted: permissions },
            state: { values: {}, policies: {} },
            actions: {},
            navigation: { push: route => { void navigate({ to: route as never }) } },
          }}
          data={runtime.entityData}
          entityId={entityId}
          tables={runtime.tableRows}
          messages={[
            ...(runtime.messages ?? []),
            ...validationErrors.map((error, index) => ({ key: `action-field-${index}`, severity: 'error' as const, message: error.message, fieldKey: error.field })),
            ...(actionError ? [{ key: 'action-error', severity: 'error' as const, message: actionError }] : []),
          ]}
          onRetry={() => { void runtime.refetch() }}
          tableQueryStates={runtime.tableQueryStates}
          tableTotals={runtime.tableTotals}
        loadingTables={runtime.loadingTables}
          lookupBindings={runtime.lookupBindings}
          onTabChange={onTabChange}
          onTableQueryChange={runtime.setTableQuery}
          overlay={runtime.userOverlay}
          onOverlayChange={runtime.updateUserOverlay}
          onOverlayReset={runtime.resetUserOverlay}
          onAction={handleAction}
          requestedSectionKey={requestedSectionKey}
        />
      </div>

      {stage === 'input' && pendingAction && (() => {
        const actionDef = schemaQuery.data?.actions?.find((a) => a.key === pendingAction.actionKey)
          ?? findRowAction(pendingAction.actionKey) as ScreenActionDefinition | undefined
        return actionDef ? (
          <BezugsKontext.Provider value={{ partner: bezugsPartner(runtime.entityData) }}>
          <ActionInputDialog
            action={actionDef}
            initialValues={pendingAction.payload}
            error={actionError ?? undefined}
            submitLabel={isDocflowEdit(actionDef) ? 'Entwurf speichern' : undefined}
            open
            onCancel={resetDialogs}
            onSubmit={(werte) => { void advanceFromInput({ ...pendingAction, payload: { ...pendingAction.payload, ...werte } }) }}
          />
          </BezugsKontext.Provider>
        ) : null
      })()}

      {/* UIX-047: Confirmation Dialog — danger-aware styling */}
      <AlertDialog
        open={stage === 'confirm'}
        onOpenChange={(open) => { if (!open) resetDialogs() }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              {pendingAction?.dangerLevel === 'critical' || pendingAction?.dangerLevel === 'high' ? (
                <ShieldAlert className="h-5 w-5 text-destructive" />
              ) : pendingAction?.dangerLevel === 'moderate' ? (
                <AlertTriangle className="h-5 w-5 text-status-warning" />
              ) : null}
              Aktion bestätigen
            </AlertDialogTitle>
            <AlertDialogDescription asChild>
              <div>
                <p>
                  Möchten Sie <strong>{pendingAction?.label}</strong> wirklich ausführen?
                </p>
                {(pendingAction?.dangerLevel === 'critical' || pendingAction?.dangerLevel === 'high') && (
                  <p className="mt-2 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive">
                    Diese Aktion ist unwiderruflich und kann weitreichende Folgen haben.
                  </p>
                )}
                {pendingAction?.dangerLevel === 'moderate' && (
                  <p className="mt-2 text-sm text-status-warning">
                    Diese Aktion kann nicht ohne weiteres rückgängig gemacht werden.
                  </p>
                )}
              </div>
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={resetDialogs}>Abbrechen</AlertDialogCancel>
            <AlertDialogAction
              className={
                pendingAction?.dangerLevel === 'critical' || pendingAction?.dangerLevel === 'high'
                  ? 'bg-destructive text-destructive-foreground hover:bg-destructive/90'
                  : ''
              }
              onClick={(event) => {
                // The action advances the controlled flow. Radix must not close it
                // afterwards and reset the newly opened preview or audit stage.
                event.preventDefault()
                if (pendingAction) void advanceFromConfirm(pendingAction)
              }}
            >
              Bestätigen
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {/* UIX-047: dryRun Preview Dialog — human-readable proposedChanges */}
      <Dialog open={stage === 'preview'} onOpenChange={(open) => { if (!open) resetDialogs() }}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Vorschau: {pendingAction?.label}</DialogTitle>
            <DialogDescription>
              Die folgenden Änderungen werden nach Bestätigung durchgeführt.
            </DialogDescription>
          </DialogHeader>
          <div className="rounded-md border bg-muted/40 p-3 text-sm">
            {dryRunResult?.proposedChanges && dryRunResult.proposedChanges.length > 0 ? (
              <ul className="space-y-1.5">
                {dryRunResult.proposedChanges.map((change, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-foreground/40" />
                    <span>{renderProposedChange(change, i)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">Keine Vorab-Änderungen verfügbar.</p>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={resetDialogs}>Abbrechen</Button>
            <Button
              onClick={() => {
                if (pendingAction) void advanceFromPreview(pendingAction)
              }}
            >
              Ausführen
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* UIX-047: Audit Reason Dialog — min 10 chars, better hint */}
      <Dialog open={stage === 'audit'} onOpenChange={(open) => { if (!open) resetDialogs() }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Begründung erforderlich</DialogTitle>
            <DialogDescription asChild>
              <div>
                <p>
                  Bitte geben Sie eine Begründung für <strong>{pendingAction?.label}</strong> an.
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Die Begründung wird im Audit-Log festgehalten und ist für Revisionen nachvollziehbar.
                </p>
              </div>
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <Label htmlFor="audit-reason">
              Begründung <span className="text-muted-foreground">(mindestens 10 Zeichen)</span>
            </Label>
            <Input
              id="audit-reason"
              value={auditReason}
              onChange={(e) => setAuditReason(e.target.value)}
              placeholder="z. B. Kundenwunsch, Fehlerkorrektur…"
              autoFocus
            />
            {auditReason.length > 0 && auditReason.trim().length < 10 && (
              <p className="text-xs text-destructive">
                Bitte mindestens 10 Zeichen eingeben ({10 - auditReason.trim().length} fehlen).
              </p>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={resetDialogs}>Abbrechen</Button>
            <Button
              disabled={auditReason.trim().length < 10}
              onClick={() => void advanceFromAudit()}
            >
              Bestätigen & Ausführen
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
