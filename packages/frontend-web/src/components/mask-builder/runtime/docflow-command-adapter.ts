import { docflowConversionQuantities } from './docflow-convert-input'
import type { ScreenActionDefinition } from '../schema'
import { actionIsEnabled } from '../governance/screen-context'
import type { ActionRequest, ActionResult, ActionRuntimeOptions } from './ActionRuntime'

const paths = {
  update: '',
  release: '/release', post: '/post', reverse: '/reverse', convert: '/convert',
  approval_request: '/approvals', approval_decide: '/approvals/{approval_id}/decision',
  confirm: '/confirm', store: '/store',
  // Z2d (08.12.2026): Strecke bestaetigen, Sammelrechnung, Positionen laut Rechnung
  strecke_bestaetigen: '/strecke-bestaetigen', quelle_uebernehmen: '/quellen', position_korrigieren: '/items',
  // P1: Vorlage des Sachkundenachweises am Abgabebeleg
  'psm.sachkunde_vorlage': '/psm-sachkunde/vorlage',
} as const
const fields = {
  update: ['currency', 'document_date', 'source_ref', 'items'],
  release: [], post: ['posting_date'], reverse: ['reason'], convert: ['quantities_by_source_item_id', 'supplier_id'],
  approval_request: ['reason'], approval_decide: ['note'],
  confirm: [], store: ['lager'],
  strecke_bestaetigen: ['liefer_datum'], quelle_uebernehmen: ['quelle'], position_korrigieren: ['positionen', 'grund'],
  'psm.sachkunde_vorlage': ['inhaber_name', 'nachweis_nr', 'ausstellende_stelle', 'ausweis_geprueft', 'abholer', 'vollmacht_geprueft'],
} as const
const methods: Partial<Record<keyof typeof paths, 'PUT' | 'PATCH'>> = { update: 'PUT', position_korrigieren: 'PATCH' }

/** Transport adaptation, never domain logic or a grant of permission. */
export function prepareDocflowCommand(action: ScreenActionDefinition, req: ActionRequest,
  opts: ActionRuntimeOptions, idempotencyKey: string): { url: string; method: 'POST' | 'PUT' | 'PATCH'; body: Record<string, unknown> } {
  const binding = action.commandBinding
  if (!binding || binding.adapter !== 'docflow.v1' || !Object.prototype.hasOwnProperty.call(paths, binding.command)) {
    throw new Error('DocFlow-Command-Adapter fehlt oder ist unbekannt.')
  }
  if (req.bindingSnapshot && req.bindingSnapshot !== JSON.stringify(binding)) throw new Error('Command-Metadaten haben sich geaendert. Bitte erneut pruefen.')
  if (opts.isAgentCaller) throw new Error('Schreibende DocFlow-Agentenaktionen sind nicht freigeschaltet.')
  const command = binding.command
  const entityId = opts.entityId
  if (!entityId || req.entityId && req.entityId !== entityId) throw new Error('Belegbindung fehlt oder widerspricht dem Aufruf.')
  const expectedEndpoint = `/api/v1/docflow/{entity_id}${paths[command]}`
  const method = methods[command] ?? 'POST'
  if (action.commandEndpoint !== expectedEndpoint || (action.method ?? 'POST') !== method) {
    throw new Error('DocFlow-Endpoint widerspricht dem versionierten Kommando.')
  }
  const data = opts.entityData
  const available = Array.isArray(data?.aktionen) ? data.aktionen as Record<string, unknown>[] : []
  const serverAction = available.find(candidate => candidate.key === (binding.stateAction ?? action.key))
  if (!actionIsEnabled(action, data) || serverAction?.erlaubt !== true) {
    throw new Error('Diese Aktion ist im aktuellen Belegzustand gesperrt.')
  }
  if (req.mode !== 'execute' && (command !== 'convert' || !binding.preview || req.mode !== 'dryRun')) {
    throw new Error('Dieses DocFlow-Kommando bietet keine schreibfreie Vorschau.')
  }
  const version = req.expectedVersion ?? data?.version
  if (!Number.isInteger(version) || Number(version) < 1) throw new Error('Belegversion fehlt.')
  if (data?.version !== version) throw new Error('Belegversion hat sich geaendert. Bitte erneut pruefen.')
  const payload = req.payload ?? {}
  const allowed = fields[command] as readonly string[]
  if (Object.keys(payload).some(key => !allowed.includes(key))) {
    throw new Error('Unzulaessige Eingaben fuer das DocFlow-Kommando.')
  }
  const body: Record<string, unknown> = { ...payload }
  let url = expectedEndpoint.replace('{entity_id}', encodeURIComponent(entityId))
  if (command === 'approval_request') {
    const target = binding.defaults?.action
    if (target !== 'post' && target !== 'reverse') throw new Error('Freigabeaktion fehlt.')
    body.action = target
  } else if (command === 'approval_decide') {
    const approvalId = serverAction?.approval_id
    if (typeof approvalId !== 'string' || !approvalId || req.approvalId !== approvalId || typeof binding.defaults?.granted !== 'boolean' ||
      !['post', 'reverse'].includes(String(binding.defaults?.action))) {
      throw new Error('Konkrete Freigabebindung fehlt.')
    }
    url = url.replace('{approval_id}', encodeURIComponent(approvalId))
    body.granted = binding.defaults.granted
  } else if (command === 'psm.sachkunde_vorlage') {
    // Haelt eine Vorlage fest und aendert den Beleg nicht: ohne Belegversion, einmalig je Beleg (Server prueft).
    body.ausweis_geprueft = payload.ausweis_geprueft === true
    body.vollmacht_geprueft = payload.vollmacht_geprueft === true
  } else {
    if (idempotencyKey.length < 8 || idempotencyKey.length > 120) throw new Error('Idempotenzschluessel fehlt oder ist ungueltig.')
    body.expected_version = version
    body.idempotency_key = idempotencyKey
    if (command === 'convert') {
      const target = binding.defaults?.target_doc_type
      if (typeof target !== 'string' || !target) throw new Error('Folgebelegart fehlt.')
      body.target_doc_type = target
      if (payload.quantities_by_source_item_id !== undefined || action.inputFields?.some(field => field.key === 'quantities_by_source_item_id')) {
        body.quantities_by_source_item_id = docflowConversionQuantities(payload.quantities_by_source_item_id)
      }
      body.dry_run = req.mode === 'dryRun'
      // Streckenbestellung aus dem Auftrag (Z2d-4): Lieferant der Direktlieferung.
      if (typeof payload.supplier_id === 'string' && payload.supplier_id.trim()) body.supplier_id = payload.supplier_id.trim()
    }
    if (command === 'position_korrigieren') {
      const zeilen = Array.isArray(payload.positionen) ? payload.positionen as Record<string, unknown>[] : []
      body.positionen = zeilen.map(zeile => ({ item_id: zeile.item_id, quantity: zeile.quantity, unit_price: zeile.unit_price }))
    }
    if (command === 'reverse') {
      const reason = req.auditReason ?? payload.reason
      if (typeof reason !== 'string' || reason.trim().length < 3 || reason.length > 300) throw new Error('Stornogrund fehlt oder ist ungueltig.')
      body.reason = reason.trim()
    }
  }
  return { url, method, body }
}

export function docflowCommandResult(action: ScreenActionDefinition, req: ActionRequest,
  opts: ActionRuntimeOptions, response: unknown): ActionResult {
  const data = response as Record<string, unknown> | null
  const command = action.commandBinding?.command
  const base = { actionKey: req.actionKey, mode: req.mode }
  if (command === 'update') {
    const version = req.expectedVersion ?? opts.entityData?.version
    if (data?.id !== opts.entityId || data?.status !== 'draft' ||
      !Number.isInteger(version) || data?.version !== Number(version) + 1 || !Array.isArray(data?.items)) {
      return { ...base, success: false, error: 'Bearbeitungsantwort entspricht nicht dem Belegvertrag.' }
    }
    return { ...base, success: true, summary: 'Belegentwurf gespeichert.', affectedIds: [String(data.id)] }
  }
  if (command === 'approval_request' || command === 'approval_decide') {
    const status = command === 'approval_request' ? ['requested', 'granted'] :
      [action.commandBinding?.defaults?.granted ? 'granted' : 'denied']
    const sourceKey = action.commandBinding?.stateAction ?? action.key
    const serverActions = opts.entityData?.aktionen as Record<string, unknown>[] | undefined
    const approvalId = serverActions?.find(candidate => candidate.key === sourceKey)?.approval_id
    if (typeof data?.id !== 'string' || !status.includes(String(data.status)) ||
      data.action !== action.commandBinding?.defaults?.action || command === 'approval_decide' && data.id !== approvalId) {
      return { ...base, success: false, error: 'Freigabeantwort entspricht nicht dem Aufrufvertrag.' }
    }
    return { ...base, success: true, summary: command === 'approval_request' ? 'Freigabe angefragt.' :
      action.commandBinding?.defaults?.granted ? 'Freigabe erteilt.' : 'Freigabe abgelehnt.' }
  }
  if (command === 'psm.sachkunde_vorlage') {
    return typeof data?.id === 'string' && data.grundlage === 'vorlage'
      ? { ...base, success: true, summary: 'Sachkunde-Vorlage erfasst.', affectedIds: opts.entityId ? [opts.entityId] : [] }
      : { ...base, success: false, error: 'Antwort zur Sachkunde-Vorlage entspricht nicht dem Aufrufvertrag.' }
  }
  const expectedStatus = req.mode === 'dryRun' ? 'dry_run' : 'ok'
  if (data?.command !== command || data?.status !== expectedStatus || data?.source_doc_id !== opts.entityId) {
    return { ...base, success: false, error: 'DocFlow-Antwort entspricht nicht dem Aufrufvertrag.' }
  }
  const payload = data.payload as Record<string, unknown> | undefined
  const rows = req.payload?.quantities_by_source_item_id
  const quantities = Array.isArray(rows) ? rows.filter(row => typeof row.quantity === 'number' && row.quantity > 0)
    .map(row => ({ description: `${String(row.article_number ?? row.line_number ?? '')}: ${String(row.quantity)} ${String(row.unit ?? '')}`.trim() })) : []
  return { ...base, success: true, summary: req.mode === 'dryRun' ? 'Folgebeleg-Vorschau ohne Speicherung.' : 'Belegaktion abgeschlossen.',
    proposedChanges: req.mode === 'dryRun' ? [{ description: `${action.label} – Positionen: ${String(payload?.item_count ?? '')}` }, ...quantities] : undefined,
    affectedIds: [data.source_doc_id, data.target_doc_id, data.posting_id].filter((value): value is string => typeof value === 'string' && Boolean(value)) }
}

export function docflowErrorResult(req: ActionRequest, error: unknown): ActionResult {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  const validationErrors = Array.isArray(detail) ? detail.map((item: { loc?: unknown[]; msg?: string }) => ({
    field: item.loc?.slice(1).join('.'), message: item.msg ?? 'Ungueltige Eingabe', severity: 'blocking' as const,
  })) : undefined
  return { actionKey: req.actionKey, mode: req.mode, success: false, validationErrors,
    error: typeof detail === 'string' ? detail : error instanceof Error ? error.message : 'DocFlow-Aufruf fehlgeschlagen.' }
}
