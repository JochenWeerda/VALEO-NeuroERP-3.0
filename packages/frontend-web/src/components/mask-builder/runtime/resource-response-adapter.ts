import type { ScreenActionDefinition } from '../schema'

import type { ActionRequest, ActionResult, ActionRuntimeOptions } from './ActionRuntime'



/** Execute-only compatibility for fixed human REST handlers, never an agent command. */

const UNFALL_ENDPOINT = '/api/v1/fuhrpark/fahrzeuge/{entity_id}/unfall-anzeige'

const RESOURCE_ROUTES: Record<string, string[]> = {
  'einkauf/angebot': ['PUT /api/v1/einkauf/angebote/{entity_id}'],
  'einkauf/anlieferavis': ['PUT /api/v1/einkauf/anlieferavis/{entity_id}'],
  'fuhrpark/fahrzeug-stamm': [`POST ${UNFALL_ENDPOINT}`, 'POST /api/v1/fuhrpark/fahrzeuge/{entity_id}/drucker-einrichten'],
  'stammdaten/individuelle-artikelnummer': ['PATCH /api/v1/artikel/individuelle-nummern/{entity_id}'],
  'crm/kontakt': ['PUT /api/v1/crm/contacts/{entity_id}'],

  'agrar/saatgut/sorte': ['PUT /api/v1/agrar/varieties/{entity_id}'],

  'crm/campaign-template': ['DELETE /api/v1/crm/campaigns/templates/{entity_id}', 'PUT /api/v1/crm/campaigns/templates/{entity_id}', 'POST /api/v1/crm/campaigns/templates/{entity_id}/duplicate'],

  'crm/campaign': ['DELETE /api/v1/crm/campaigns/{entity_id}', 'PUT /api/v1/crm/campaigns/{entity_id}', ...['activate','pause','resume','complete','archive','recipients'].map(key => `POST /api/v1/crm/campaigns/{entity_id}/${key}`)],

  'crm/consent': ['PUT /api/v1/crm/consents/{entity_id}', 'POST /api/v1/crm/consents/{entity_id}/revoke', 'POST /api/v1/crm/consents/{entity_id}/resend-confirmation'],

  'crm/gdpr-request': ['verify','reject','export','delete'].map(key => `POST /api/v1/gdpr/requests/{entity_id}/${key}`),

  'crm/segment': ['PUT /api/v1/crm/segments/{entity_id}', 'DELETE /api/v1/crm/segments/{entity_id}', 'POST /api/v1/crm/segments/{entity_id}/calculate', 'POST /api/v1/crm/segments/{entity_id}/members', 'POST /api/v1/crm/segments/{entity_id}/members/remove'],

  // Bearbeiten der Stamm-ObjectPages (gleich app/core/stamm_bearbeiten_vertraege.BEARBEITEN_WEGE, 02.12.2026).
  'agrar/duenger': ['PATCH /api/v1/agrar/duenger/{entity_id}'],
  'agrar/psm': ['PUT /api/v1/agrar/psm/{entity_id}'],
  'agrar/saatgut': ['PATCH /api/v1/agrar/saatgut/{entity_id}'],
  'crm/betriebsprofil': ['PUT /api/v1/crm/betriebsprofile/{entity_id}'],
  'artikel/zoll-intrastat': ['PUT /api/v1/intrastat/meldungen/{entity_id}'],
  'fibu/anlage': ['PATCH /api/v1/finance/asset-accounting/assets/{entity_id}'],
  'finance/bank-account': ['PUT /api/v1/finance/bank-accounts/{entity_id}'],
  'futtermittel/einzelfuttermittel/stamm/new': ['PUT /api/v1/futter/einzelfuttermittel/{entity_id}'],
  'futtermittel/mischfuttermittel/stamm/new': ['PUT /api/v1/futter/mischfuttermittel/{entity_id}'],
  'lager/article-stock': ['PUT /api/v1/articles/{entity_id}'],
  'personal/mitarbeiter': ['PUT /api/v1/personal/mitarbeiter/{entity_id}'],
  'personal/mitarbeiter/neu': ['PUT /api/v1/personal/mitarbeiter/{entity_id}'],
  'service/anfrage': ['PUT /api/v1/service/anfragen/{entity_id}'],
  // Firmenangaben: ein Objekt je Mandant (entityId "current", Antwort id "current"), 26.12.2026.
  'setup/firma': ['POST /api/v1/mandant/firmenangaben/actions/pflegen'],
  'transporte/fahrer-detail': ['PATCH /api/v1/transporte/fahrer/{entity_id}'],

}

export function checkResourceAction(action: ScreenActionDefinition, req: ActionRequest, opts: ActionRuntimeOptions): void {

  const route = `${action.method ?? 'POST'} ${action.commandEndpoint ?? ''}`

  if (action.responseAdapter !== 'resource.v1' || !opts.entityId || ['.', '..'].includes(opts.entityId) || opts.entityId.length > 128 || /[\s/\\?#]/.test(opts.entityId) || opts.isAgentCaller || action.forbiddenForAgents !== true

    || req.mode !== 'execute' || !RESOURCE_ROUTES[opts.screenId]?.includes(route)) throw new Error('REST-Ressourcenaktion ist für diesen Aufruf gesperrt.')

}



export function resourceActionResult(action: ScreenActionDefinition, req: ActionRequest, opts: ActionRuntimeOptions, body: unknown, status?: number): ActionResult {
  const deletion = action.method === 'DELETE' && ['DELETE /api/v1/crm/campaigns/{entity_id}', 'DELETE /api/v1/crm/campaigns/templates/{entity_id}'].includes(`${action.method} ${action.commandEndpoint}`)
  if (deletion && status === 204 && (body == null || body === '') && opts.entityId && !['.', '..'].includes(opts.entityId) && !/[\s/\\?#]/.test(opts.entityId) && opts.entityId.length <= 128) {
    return { actionKey: req.actionKey, mode: req.mode, success: true, resourceId: opts.entityId, affectedIds: [opts.entityId] }
  }
  if (deletion) throw new Error('Die Löschung wurde nicht eindeutig bestätigt.')

  const envelope = body && typeof body === 'object' ? body as Record<string, unknown> : undefined
  const item = action.method === 'PUT' && action.commandEndpoint === '/api/v1/crm/contacts/{entity_id}' ? envelope?.data : envelope
  const resource = item && typeof item === 'object' ? item as Record<string, unknown> : undefined

  const id = resource?.id

  const unfall = action.method === 'POST' && action.commandEndpoint === UNFALL_ENDPOINT
  const createsChild = unfall || action.method === 'POST' && (action.commandEndpoint?.endsWith('/duplicate') || action.commandEndpoint === '/api/v1/crm/campaigns/{entity_id}/recipients')

  if ((unfall && resource?.fahrzeug_id !== opts.entityId) || typeof id !== 'string' || !id.trim() || ['.', '..'].includes(id) || id.length > 128 || /[\s/\\?#]/.test(id)

    || (createsChild ? id === opts.entityId : id !== opts.entityId)

    || action.commandEndpoint === '/api/v1/crm/campaigns/{entity_id}/recipients' && resource?.campaign_id !== opts.entityId) throw new Error('Die Serverantwort bestätigt die betroffene Ressource nicht.')

  // Die Zusammenfassung des Servers (z. B. "Für Rechnungen fehlt noch: ...") erscheint in der Erfolgsmeldung; nur
  // Klartext begrenzter Laenge, nie ein Objekt.
  const text = typeof resource?.summary === 'string' ? resource.summary.trim() : ''
  const summary = text && text.length <= 500 ? text : undefined
  return { actionKey: req.actionKey, mode: req.mode, success: true, resourceId: id, affectedIds: createsChild && opts.entityId ? [opts.entityId, id] : [id],
    ...(summary ? { summary } : {}) }

}



export function prefillDeclaredInputs(action: ScreenActionDefinition, entity: Record<string, unknown>, payload: Record<string, unknown>): Record<string, unknown> {

  if (action.inputPrefill !== 'entity') return payload

  return Object.fromEntries((action.inputFields ?? []).map(field => [field.key, entity[field.key]]).filter(([, value]) => value !== undefined))

}



export function resourceActionPayload(action: ScreenActionDefinition, payload: Record<string, unknown>): Record<string, unknown> {

  return Object.fromEntries((action.inputFields ?? []).filter(field => Object.prototype.hasOwnProperty.call(payload, field.key)).map(field => [field.key, payload[field.key]]))

}
