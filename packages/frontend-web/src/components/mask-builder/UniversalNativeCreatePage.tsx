import { Button } from '@/components/ui/button'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useLocation, useNavigate, useSearchParams } from '@/app/routing/typed-router'
import { useScreenDefinition } from '@/lib/api/masks'
import { apiClient } from '@/lib/api-client'
import { useAuth } from '@/hooks/useAuth'
import { getAccessToken } from '@/lib/auth'
import { tenantFromToken } from '@/lib/tenant-from-token'
import { checkedInvoicePrefill, clearInboxPrefill, inboxPrefillToCreationValues, type InboxQueueItem } from '@/components/adaptive-workspace/inbox'
import { UniversalMaskRenderer } from './UniversalMaskRenderer'
import { compileRenderPlanFromScreenDefinition } from './render-plan/schema-compiler'
import { useUniversalFormState } from './runtime/useUniversalFormState'
import { useScreenPermissions } from './runtime/screen-permissions'
import type { ScreenDefinition } from './schema'
import { prepareDocflowCreation } from './runtime/docflow-create-input'
import { EntwurfOeffnen } from './runtime/EntwurfOeffnen'
import { absprungZiel, anlageLabel, holeEntwurf, leseUebernahme, merkeEntwurf, ruecksprungZiel } from './runtime/stamm-ruecksprung'

/** Creation stays in the native ScreenDefinition/RenderPlan/form-state chain. */
export function UniversalNativeCreatePage({ screenId, testId }: { screenId: string; testId?: string }): JSX.Element {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const location = useLocation()
  const aktuellerPfad = location.pathname + location.search
  const inboxId = searchParams.get('inbox')?.trim() || null
  // Rueckkehr aus einer Stammanlage (neuer Partner/Artikel): Entwurf wiederherstellen, Bezug setzen.
  const uebernahme = useMemo(() => leseUebernahme(searchParams), [searchParams])
  const { user } = useAuth()
  // Cache isolation only. The authenticated backend remains the tenant authority.
  const tokenTenantId = inboxId ? tenantFromToken(getAccessToken()) : null
  const schemaQuery = useScreenDefinition(screenId)
  const original = schemaQuery.data
  const permissions = useScreenPermissions(original)
  const screen = useMemo<ScreenDefinition | undefined>(() => {
    if (!original) return undefined
    const layout = original.creation?.layout
    if (layout && original.creation?.fields) {
      // Declared arrangement (Belegeinstieg wie L3): partner on top, positions open, the prefilled rest in a register.
      const byKey = new Map(original.creation.fields.map(field => [field.key, field]))
      const pick = (keys: string[]) => keys.flatMap(key => byKey.get(key) ?? [])
      return {
        ...original,
        dataSources: [],
        actions: [],
        summary: [],
        fields: pick(layout.fields),
        tabs: layout.tabs.map(tab => ({
          key: tab.key, label: tab.label, fields: pick(tab.fields), tables: [], lazy: false,
          ...(tab.collapsed ? { collapsed: true } : {}),
        })),
      }
    }
    // Unsaved entities have no related registers, lifecycle actions or live totals.
    return {
      ...original,
      dataSources: [],
      actions: [],
      summary: [],
      fields: original.creation?.fields ?? original.fields,
      tabs: original.creation?.fields ? [] : (original.tabs ?? []).filter(tab => (tab.fields ?? []).length > 0).map(tab => ({
        ...tab, dataSourceKey: undefined, tables: [], lazy: false,
      })),
    }
  }, [original])
  const canCreate = Boolean(original?.creation && permissions.includes(original.creation.permission))
  const isInvoiceCreate = screenId === 'beleg/purchase-invoice' && original?.documentVariant?.variantId === 'purchase_invoice'
  const inboxQuery = useQuery({
    queryKey: ['native-create-inbox-prepare', user?.sub ?? null, tokenTenantId, screenId, inboxId],
    enabled: Boolean(inboxId && isInvoiceCreate && user?.sub && tokenTenantId && canCreate),
    queryFn: async () => {
      if (!inboxId) throw new Error('Inbox-ID fehlt.')
      const response = await apiClient.post<{ ok: boolean; booking_allowed: boolean; item: InboxQueueItem }>(
        `/api/mcp/documents/inbox/${encodeURIComponent(inboxId)}/prepare`, {},
      )
      return checkedInvoicePrefill(response.data, inboxId)
    },
    retry: false,
    staleTime: 0,
    gcTime: 0,
    refetchOnMount: 'always',
    refetchOnWindowFocus: false,
  })
  const prefillEndpoint = original?.creation?.prefillEndpoint
  const prefillQuery = useQuery({
    // Per person and mask: the server returns the same reservation again, so a refetch is harmless.
    queryKey: ['native-create-prefill', user?.sub ?? null, screenId, prefillEndpoint],
    enabled: Boolean(prefillEndpoint && canCreate),
    queryFn: async () => (await apiClient.post<Record<string, unknown>>(prefillEndpoint as string, {})).data ?? {},
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  })
  // Best effort: without a prefill (e.g. reservation failed) the field stays empty; the server still numbers on create.
  const prefillPending = Boolean(prefillEndpoint && canCreate && prefillQuery.isPending)
  const intentRef = useRef<{ signature: string; key: string } | null>(null)
  const destinationRef = useRef<string | null>(null)
  const form = useUniversalFormState({
    screen,
    initialValues: original?.creation?.defaults,
    onSubmit: async values => {
      if (!original?.creation || !canCreate) throw new Error('Keine Berechtigung zur Anlage.')
      const fields = original.creation.fields ?? [...(original.fields ?? []), ...(original.tabs ?? []).flatMap(tab => tab.fields ?? [])]
      const allowed = new Set(fields.filter(field => !field.readOnly).map(field => field.key))
      // Form values overwrite defaults; defaults may carry non-form payloads (e.g. empty arrays).
      const fromForm = Object.fromEntries(Object.entries(values)
        .filter(([key, value]) => allowed.has(key) && value !== undefined && value !== ''))
      let payload: Record<string, unknown> = { ...(original.creation.defaults ?? {}), ...fromForm }
      payload = Object.fromEntries(Object.entries(payload).filter(([key, value]) =>
        (allowed.has(key) || Object.prototype.hasOwnProperty.call(original.creation?.defaults ?? {}, key))
        && value !== undefined && value !== ''))
      if (original.creation.adapter === 'docflow.create.v1') {
        const signature = JSON.stringify([screenId, original.documentVariant, original.creationContext, payload])
        if (intentRef.current?.signature !== signature) intentRef.current = { signature, key: crypto.randomUUID() }
        payload = prepareDocflowCreation(original, payload, intentRef.current.key)
      }
      if (original.creation.requiresIdempotencyKey && original.creation.adapter !== 'docflow.create.v1') {
        const signature = JSON.stringify([screenId, original.creation.endpoint, payload])
        if (intentRef.current?.signature !== signature) intentRef.current = {signature, key: crypto.randomUUID()}
        payload = {...payload, idempotency_key: intentRef.current.key}
      }
      const envelope = original.creation.payloadEnvelope
      const requestBody: Record<string, unknown> = envelope
        ? { [envelope]: payload }
        : payload
      const response = await apiClient.post<Record<string, unknown>>(original.creation.endpoint, requestBody)
      const idKey = original.creation.responseIdKey ?? 'id'
      const body = response.data ?? {}
      const nested = body.data && typeof body.data === 'object' ? body.data as Record<string, unknown> : undefined
      const createdId = body[idKey] ?? nested?.[idKey]
      if (createdId == null || createdId === '') throw new Error('Anlageantwort enthält keine Datensatz-ID.')
      if (original.creation.adapter === 'docflow.create.v1' && (body.doc_type !== original.documentVariant?.variantId ||
        body.status !== 'draft' || body.version !== 1 ||
        (body.screen_context as { screen_id?: string } | undefined)?.screen_id !== original.id ||
        (body.screen_context as { definition_hash?: string } | undefined)?.definition_hash !== original.creationContext?.definition_hash)) {
        throw new Error('Anlageantwort entspricht nicht dem geprueften Belegauftrag.')
      }
      // Aus einem Beleg aufgerufen: mit dem neuen Datensatz dorthin zurueck, sonst in seine Akte.
      destinationRef.current = ruecksprungZiel(searchParams, String(createdId), anlageLabel(body, values))
        ?? original.creation.detailRoute.replace('{entity_id}', encodeURIComponent(String(createdId)))
    },
  })
  useEffect(() => {
    // Navigate after the successful form commit has removed the unsaved-changes guard.
    if (form.submitState !== 'success' || form.dirtyState.isDirty || !destinationRef.current) return
    const destination = destinationRef.current
    destinationRef.current = null
    navigate(destination)
  }, [form.submitState, form.dirtyState.isDirty, navigate])
  const initialized = useRef<string>()
  const formContext = JSON.stringify([screenId, original?.creationContext?.definition_hash,
    original?.creation?.endpoint, inboxId, user?.sub, tokenTenantId, uebernahme])
  useEffect(() => {
    if (!original?.creation || initialized.current === formContext || (inboxId && (!inboxQuery.data || inboxQuery.isFetching))
      || prefillPending) return
    const defaults = original.creation.defaults ?? {}
    const allowed = new Set((original.creation.fields ?? [])
      .filter(field => !field.readOnly).map(field => field.key))
    const suggested = inboxId && inboxQuery.data ? inboxPrefillToCreationValues(inboxQuery.data) : {}
    const values = Object.fromEntries(Object.entries(suggested)
      .filter(([key, value]) => allowed.has(key) && value !== undefined && value !== ''))
    const creationKeys = new Set((original.creation.fields ?? []).map(field => field.key))
    const prefill = Object.fromEntries(Object.entries(prefillQuery.data ?? {})
      .filter(([key, value]) => creationKeys.has(key) && value !== undefined && value !== null && value !== ''))
    form.resetForm({ ...defaults, ...prefill, ...values })
    if (uebernahme && allowed.has(uebernahme.feld)) {
      // Rueckkehr aus der Stammanlage: der Entwurf und der neue Bezug sind Eingaben, keine Vorgaben - Speichern bleibt
      // moeglich, und der Schutz vor ungespeicherten Aenderungen greift wieder.
      const entwurf = { ...holeEntwurf(screenId), [uebernahme.feld]: uebernahme.id }
      Object.entries(entwurf)
        .filter(([key, value]) => allowed.has(key) && value !== undefined && value !== '')
        .forEach(([key, value]) => form.setValue(key, value))
    }
    initialized.current = formContext
  }, [original, formContext, inboxId, inboxQuery.data, inboxQuery.isFetching, form.resetForm, form.setValue, screenId,
    uebernahme, prefillPending, prefillQuery.data])
  useEffect(() => { clearInboxPrefill() }, [])
  const plan = useMemo(() => screen ? compileRenderPlanFromScreenDefinition(screen, { permissions }) : undefined,
    [screen, permissions])
  // Sprung in die Stammanlage: Entwurf merken, Formular als unveraendert markieren (sonst haelt der Schutz vor
  // ungespeicherten Aenderungen den Sprung auf), dann navigieren.
  const [absprung, setAbsprung] = useState<string | null>(null)
  const formRef = useRef(form)
  formRef.current = form
  useEffect(() => {
    if (!absprung || form.dirtyState.isDirty) return
    setAbsprung(null)
    navigate(absprung)
  }, [absprung, form.dirtyState.isDirty, navigate])
  const uebernahmeFeld = uebernahme?.feld
  const uebernahmeLabel = uebernahme?.label
  const lookupBindings = useMemo(() => Object.fromEntries((original?.creation?.fields ?? [])
    .filter(field => field.type === 'lookup' && field.dataSourceKey)
    .map(field => {
      const quelle = original?.creation?.dataSources?.find(source => source.key === field.dataSourceKey)
      const createRoute = quelle?.createRoute
      return [field.key, { fieldKey: field.key,
        lookupEndpoint: quelle?.endpoint ?? '',
        minSearchChars: 2, resultLimit: 25, cacheTtlMs: 0, debounceMs: 150,
        selectedLabel: uebernahmeFeld === field.key ? uebernahmeLabel : undefined,
        create: createRoute?.startsWith('/') && !createRoute.startsWith('//') ? {
          label: quelle?.createLabel ?? 'Neu anlegen',
          onCreate: () => {
            const aktuell = formRef.current
            merkeEntwurf(screenId, aktuell.values)
            setAbsprung(absprungZiel(createRoute, aktuellerPfad, field.key))
            aktuell.resetForm(aktuell.values)
          },
        } : undefined }]
    })), [original, screenId, uebernahmeFeld, uebernahmeLabel, aktuellerPfad])

  if (schemaQuery.isError) return <p role="alert">Die Anlagemaske konnte nicht geladen werden.</p>
  if (!original) return <p role="status">Anlagemaske wird geladen…</p>
  if (!original.creation) return <p role="alert">Für diese Maske ist keine Neuanlage freigegeben.</p>
  if (!canCreate) return <p role="alert">Keine Berechtigung zur Anlage.</p>
  if (inboxId && !isInvoiceCreate) return <p role="alert">Dieser Inbox-Vorschlag gehört nicht zu dieser Belegmaske.</p>
  if (inboxId && !user?.sub) return <p role="alert">Für den Inbox-Vorschlag ist eine Anmeldung erforderlich.</p>
  if (inboxId && !tokenTenantId) return <p role="alert">Der Mandant der Anmeldung konnte nicht geprüft werden.</p>
  if (inboxId && inboxQuery.isError) return <p role="alert">Der Inbox-Vorschlag konnte nicht geprüft werden.</p>
  if (inboxId && (!inboxQuery.data || inboxQuery.isFetching)) return <p role="status">Inbox-Vorschlag wird geprüft…</p>
  if (initialized.current !== formContext) return <p role="status">Anlagemaske wird vorbereitet…</p>
  const entwurfBelegart = original.creation.adapter === 'docflow.create.v1' ? original.documentVariant?.variantId : undefined
  return (
    <div data-testid={testId} data-runtime="native-create">
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" onClick={() => {
          const route = original.creation?.cancelRoute
          if (route?.startsWith('/') && !route.startsWith('//') && !route.includes('\\')
            && !Array.from(route).some(char => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)) navigate(route)
          else navigate(-1)
        }}>Abbrechen</Button>
        {entwurfBelegart && <EntwurfOeffnen belegart={entwurfBelegart} detailRoute={original.creation.detailRoute} />}
      </div>
      <UniversalMaskRenderer plan={plan} formState={form} allowedPermissions={permissions} lookupBindings={lookupBindings} />
    </div>
  )
}
