import type { ScreenActionDefinition } from '../schema'

const LINE_FIELDS = ['article_number', 'description', 'quantity', 'unit', 'unit_price',
  'discount_percent', 'tax_code', 'tax_rate', 'expense_account', 'batch_id', 'charge', 'contract_ref', 'lagerplatz', 'rc_tatbestand']

export function isDocflowEdit(action?: ScreenActionDefinition): boolean {
  return action?.commandBinding?.adapter === 'docflow.v1' && action.commandBinding.command === 'update'
}

/** Full canonical DTO only; never seed a replacement command from a paginated tab. */
export function docflowEditInput(action: ScreenActionDefinition, response: unknown,
  entityId: string, version: number | undefined, docType: unknown): Record<string, unknown> {
  const document = response as Record<string, unknown> | null
  if (!isDocflowEdit(action) || action.method !== 'PUT' || action.commandEndpoint !== '/api/v1/docflow/{entity_id}' ||
    !Number.isInteger(version) || document?.id !== entityId || document.version !== version ||
    document.doc_type !== docType || document.status !== 'draft' || !Array.isArray(document.items)) {
    throw new Error('Belegkontext ist unvollstaendig oder veraltet. Bitte neu laden.')
  }
  if (document.items.some(item => !item || typeof item !== 'object' || Array.isArray(item) ||
    (item as Record<string, unknown>).source_line_id)) {
    throw new Error('Verknuepfte Positionen benoetigen eine fachliche Korrektur statt Vollersatz.')
  }
  // Kopfbausteine flach (``<baustein>__<feld>``), nur Felder, die der Dialog fuehrt: Aendern ersetzt je Baustein,
  // ein leer gestarteter Dialog haette sonst die uebrigen Felder des Bausteins geloescht.
  const felder = new Set((action.inputFields ?? []).map(feld => feld.key))
  const bausteine = document.bausteine && typeof document.bausteine === 'object' && !Array.isArray(document.bausteine)
    ? document.bausteine as Record<string, unknown> : {}
  const kopf = Object.fromEntries(Object.entries(bausteine).flatMap(([name, inhalt]) =>
    inhalt && typeof inhalt === 'object' && !Array.isArray(inhalt)
      ? Object.entries(inhalt as Record<string, unknown>).map(([feld, wert]) => [`${name}__${feld}`, wert] as const)
      : []).filter(([key]) => felder.has(key)))
  return {
    ...kopf,
    currency: document.currency,
    document_date: typeof document.document_date === 'string' ? document.document_date.slice(0, 10) : undefined,
    source_ref: document.source_ref ?? '',
    items: document.items.map(item => Object.fromEntries(LINE_FIELDS.filter(key =>
      Object.prototype.hasOwnProperty.call(item, key)).map(key => [key, (item as Record<string, unknown>)[key]]))),
  }
}
