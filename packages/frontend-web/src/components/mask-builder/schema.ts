import type { ReactNode } from 'react'
import { FLOORPLAN_RULES } from './floorplans'
import { validTextFileDefinitions } from './runtime/text-file-contract'
import { computedDefinitionErrors } from './runtime/computed-fields'

export { FLOORPLAN_IDS, FLOORPLAN_RULES, defaultColumnNavigation, resolveSectionNavigation } from './floorplans'

export type ScreenDomain =
  | 'crm'
  | 'sales'
  | 'inventory'
  | 'finance'
  | 'agrar'
  | 'einkauf'
  | 'lager'
  | 'qualitaet'
  | 'futtermittel'
  | 'procurement'
  | 'logistics'
  | 'hr'
  | 'platform'
  | 'identity'

export type ScreenMode = 'list' | 'detail' | 'cockpit' | 'workflow' | 'wizard'
export type ScreenLayoutMode = 'desktopDense' | 'tabletTouch' | 'mobileStack'
export type ScreenFloorplan = 'worklist' | 'objectPage' | 'transaction' | 'cockpit' | 'wizard' | 'analyticalList'
export type ScreenColumnNavigation = 'single' | 'listDetail' | 'listDetailDetail'
/** `tabs`: Register, eines sichtbar. `anchors`: alle Abschnitte untereinander, Register als Sprungmarken. */
export type ScreenSectionNavigation = 'tabs' | 'anchors'
export type ScreenDensity = 'comfortable' | 'compact' | 'expertDense'
export type ScreenFieldSize = 'micro' | 'xs' | 'sm' | 'md' | 'lg' | 'xl' | 'wide' | 'full' | 'adaptive'
export type ScreenContextRail = 'none' | 'audit' | 'copilot' | 'workflow' | 'combined'
export type ScreenContextRailSection = 'audit' | 'workflow' | 'copilot' | 'collab'
export type ScreenTableProfile = 'standard' | 'financial' | 'inventory' | 'audit'
export type ScreenSummaryPlacement = 'header' | 'footer'
export type ScreenActionZone = 'header' | 'footer' | 'commit'
export type ScreenVoiceProvider = 'webspeech' | 'server'
export type ScreenAdapterType = 'native' | 'maskConfig' | 'crmMaskJson' | 'formSchema' | 'specialized'
/** Nur explizit registrierte Spezialkomponenten. Weitere Typen brauchen eigenen Dateibesitz. */
export type SpecializedComponentType = 'disposition_board' | 'intake' | 'weighing' | 'finance_workbench' | 'feed_workbench' | 'admin_workbench' | 'agrar_workbench' | 'lager_workbench' | 'pricing_workbench' | 'fleet_workbench' | 'pos_workbench'

export interface ScreenSpecializedComponent {
  type: SpecializedComponentType
  /** Stabile Registry-ID, z. B. `lkw-disposition-board`. */
  id: string
  /** Domain- und UX-Events, die die Komponente emittieren darf. */
  events?: string[]
  permissions?: string[]
  /** Live-Kanal (SSE/NATS-Projektion), z. B. `disposition.board`. */
  liveChannel?: string
}

export type ScreenFieldType =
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
  | 'table'
  | 'currency'
  | 'percentage'
  /** Menge mit Einheit (`unit` fest oder `unitField` aus den Daten). */
  | 'quantity'
  /** Buchungs- oder Meldeperiode JJJJ-MM (Monatsauswahl). */
  | 'period'
  /** Geheimnis (Passwort, Token): wird verdeckt eingegeben und nie angezeigt. */
  | 'password'

/**
 * Rechnendes Feld oder rechnende Spalte: feste Operation ueber andere Felder (Schluessel in `of`).
 * Nur Vorschau in der Maske; verbindlich rechnet der Server. `difference`, `ratio` und `percentOf`
 * nehmen genau zwei Operanden (a - b, a / b, a / b * 100), `sum` und `product` mindestens zwei.
 */
export interface ScreenComputation {
  op: 'sum' | 'product' | 'difference' | 'ratio' | 'percentOf'
  of: string[]
  /** Nachkommastellen (0-6), Vorgabe 2. */
  round?: number
}

/** Pruef- und Anzeigeformat eines Textfelds. */
export type ScreenTextFormat =
  | 'email' | 'phone' | 'iban' | 'vatId' | 'gln' | 'gtin' | 'sscc' | 'hsCode' | 'currencyCode' | 'monthDay'

export interface ScreenDataSource {
  key: string
  endpoint: string
  /** Qualifizierte Katalog-Tabelle (`domain_crm.customers`), wenn die Quelle an Persistenz bindet. */
  table?: string
  method?: 'GET' | 'POST'
  staleTimeMs?: number
  pageSize?: number
  searchParam?: string
  minSearchChars?: number
  /** Stammanlage fuer eine Auswahlquelle (z. B. ``/crm/kunden/neu``); kehrt nach dem Speichern zurueck. */
  createRoute?: string
  createLabel?: string
}

/** Lokale Textdatei: wird als UTF-8-Text gesendet. */
export interface Utf8FileContentContract {
  encoding: 'utf-8'
  maxBytes: number
  accept: ('.csv' | '.txt')[]
}

/** Lokale Binaerdatei (PDF, Excel): Signatur geprueft, als Base64 ohne Praefix gesendet. */
export interface Base64FileContentContract {
  encoding: 'base64'
  maxBytes: number
  accept: ('.pdf' | '.xlsx')[]
}

export type TextFileContentContract = Utf8FileContentContract | Base64FileContentContract

export interface ScreenFieldDefinition {
  fileContent?: TextFileContentContract
  currencyField?: string
  /** Feste Einheit einer Menge (`kg`, `t`, `Stk`). */
  unit?: string
  /** Feld mit der Einheit je Datensatz; geht vor `unit`. */
  unitField?: string
  format?: ScreenTextFormat
  /** Rechnendes Feld; immer nur lesend. */
  computed?: ScreenComputation
  key: string
  label: string
  type: ScreenFieldType
  /** Semantische Darstellungsbreite; begrenzt niemals die fachliche Eingabelaenge. */
  fieldSize?: ScreenFieldSize
  required?: boolean
  readOnly?: boolean
  placeholder?: string
  helpText?: string
  options?: Array<{ value: string | number; label: string }>
  dataSourceKey?: string
  minSearchChars?: number
  /** Suchauswahl in einer Tabellenzeile (``type: 'lookup'``): Suchweg der Zeile. */
  lookupEndpoint?: string
  /** Vorbelegung der Zeile nach der Wahl (z. B. Artikel -> Bezeichnung, Einheit, Preis, Charge). */
  fillEndpoint?: string
  /** Begrenzte Auswahl (z. B. Anschriften eines Partners): Vorschlaege schon beim Fokussieren, ohne Eingabe. */
  suggestOnFocus?: boolean
  /** Schnellanlage am Suchfeld (z. B. neue Abladestelle): POST-Weg, Knopftext und Eingabefelder. */
  createEndpoint?: string
  createLabel?: string
  createFields?: ScreenFieldDefinition[]
  /** Structured table input; adds no persistence or business command. */
  rowFields?: ScreenFieldDefinition[]
  tableEditing?: { allowAdd?: boolean; allowDelete?: boolean; maxRows?: number }
  renderHint?: 'singleLine' | 'multiLine' | 'compact' | 'touch'
}

export type ScreenColumnRenderKind =
  | 'text'
  | 'number'
  | 'currency'
  | 'date'
  | 'datetime'
  | 'status'
  | 'boolean'
  | 'quantity'
  | 'percentage'

/** Schmälere Fenster blenden von hinten aus: tertiary zuerst, primary bleibt. */
export type ScreenColumnPriority = 'primary' | 'secondary' | 'tertiary'

export interface ScreenTableColumn {
  key: string
  label: string
  width?: number
  numeric?: boolean
  sortable?: boolean
  filterable?: boolean
  renderKind?: ScreenColumnRenderKind
  currencyField?: string
  unit?: string
  unitField?: string
  /** Anzeige einer Menge in dieser Einheit (Landhandel: Masse in dt); nur Masse/Volumen, exakt umgerechnet. */
  displayUnit?: string
  /** Bezugseinheit eines Preises aus den Daten (z. B. `t` bei preis_pro_t); nur mit `displayPricePer`. */
  pricePer?: string
  /** Anzeige des Preises je dieser Einheit (Landhandel: je dt / 100 kg); exakt umgerechnet, nur Masse/Volumen. */
  displayPricePer?: string
  /** Rechnende Spalte aus anderen Werten derselben Zeile. */
  computed?: ScreenComputation
  /** Summenzeile unter der Tabelle (ueber die angezeigten Zeilen). */
  aggregate?: 'sum'
  defaultSort?: 'asc' | 'desc'
  priority?: ScreenColumnPriority
  render?: (_value: unknown, _row: Record<string, unknown>) => ReactNode
}

export interface ScreenTableDefinition {
  key: string
  label: string
  columns: ScreenTableColumn[]
  dataSourceKey?: string
  pageSize?: number
  virtualized?: boolean
  rowHeight?: number
  serverPagination?: boolean
  /** Declarative row navigation; placeholders such as {id} resolve from row data. */
  rowRouteTemplate?: string
  /** Central, data-driven row actions; rendered by FastTableRenderer. */
  rowActions?: Array<{
    key: string
    label: string
    command?: string
    /** Authored explanation of a local action; no server execution permission. */
    stubReason?: string
    /** Recht wie bei Kopfaktionen; ohne Recht blendet der Plan die Aktion aus. */
    permission?: string
    dangerLevel?: ActionDangerLevel
    requiresConfirmation?: boolean
    enabledWhen?: ScreenCondition
    visibleWhen?: { field: string; values: Array<string | number | boolean> }
    disabledWhen?: { field: string; values: Array<string | number | boolean> }
    /** Kommando-Weg der Zeile ({entity_id} = Zeilenkennung); dieselben Wege rufen CLI und MCP. */
    /** Versioned domain command shared by UI, CLI and MCP. */
    domainCommand?: string
    commandEndpoint?: string
    method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
    auditReasonRequired?: boolean
    humanApprovalRequired?: boolean
    forbiddenForAgents?: boolean
    /** Formular der Seite mit Sendeweg; nie automatisch abgeschickt (wie bei Kopfaktionen). */
    inputFlow?: { kind: 'humanForm'; submitEndpoint: string; method: 'POST' | 'PUT' | 'PATCH' | 'DELETE'; projectPermission?: boolean }
    localEffect?: ScreenActionDefinition['localEffect']
    readView?: ScreenActionDefinition['readView']
    /** Fluechtige Projektion einer einzelnen Zeile; keine Serveraenderung. */
    localRowPatch?: { identityField: string; field: string; value: string | number | boolean }
    /** Deklarierte Eingaben vor dem Kommando (Dialog der Maske, nie automatisch abgeschickt). */
    inputFields?: ScreenActionInputField[]
    /** Reine Navigation; Platzhalter wie {id} kommen aus der Zeile. */
    navigationRoute?: string
    /** Lese-Download der Zeile ({entity_id} = Zeilenkennung), z. B. eine abgelegte Unterlage ansehen. */
    download?: ScreenActionDefinition['download']
  }>
  /** Selection-based actions; payload contains selectedRows and selectedIds. */
  bulkActions?: Array<{
    key: string
    label: string
    dangerLevel?: ActionDangerLevel
    /** Kommandoweg der Sammelaktion; der Rumpf traegt die markierten Zeilen als ``ids``. */
    commandEndpoint?: string
    method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
    requiresConfirmation?: boolean
  }>
  /**
   * Details der gewaehlten Zeile als Band direkt unter der Tabelle — statt Dialog
   * oder Vollansicht. Ohne `fields` zeigt das Band alle Spalten der Tabelle.
   * Auf durchgehenden Belegseiten ist das Band ab sechs Spalten Voreinstellung;
   * `false` schaltet es ab.
   */
  rowDetail?: { fields?: ScreenRowDetailField[] } | false
  /**
   * Karte der Zeilen (24.12.2026): Punkte aus den Feldern fuer Breite/Laenge; OpenStreetMap laedt erst auf Klick.
   * Zeilen ohne gueltige Koordinaten fehlen auf der Karte, bleiben aber in der Tabelle.
   */
  map?: ScreenTableMap
}

export interface ScreenTableMap {
  latField: string
  lonField: string
  labelField?: string
  descriptionField?: string
}

export interface ScreenRowDetailField {
  key: string
  label: string
  renderKind?: ScreenColumnRenderKind
}

export type ActionDangerLevel = 'safe' | 'moderate' | 'high' | 'critical' | 'destructive'

/** Deklarative UI-Bedingung. Ein String ist ein Domänen-Policy-Pfad, den die Anwendung setzt. */
export type ScreenCondition =
  | string
  | { path: string; exists?: boolean; equals?: string | number | boolean | null; notEquals?: string | number | boolean | null }
  | { all: ScreenCondition[] }
  | { any: ScreenCondition[] }
  | { not: ScreenCondition }

/** Optionen eines Eingabefelds aus einem Endpunkt (Liste oder ``{items}``). */
export interface ScreenFieldOptionsSource {
  endpoint: string
  valueKey: string
  labelKey: string
}

/**
 * Eingabe einer Aktion. Der Mask-Builder zeichnet sie vor der Ausfuehrung
 * (``ActionInputDialog``); die Werte gehen in die Nutzlast des ``commandEndpoint``.
 */
export interface ScreenActionInputField extends ScreenFieldDefinition {
  optionsSource?: ScreenFieldOptionsSource
  /** Optional group heading in the action dialog. */
  section?: string
  /** Send null when a previously populated value is cleared. */
  clearable?: boolean
}

export interface ScreenActionDefinition {
  /** Read-only related rows, rendered by the shared Studio runtime. */
  readView?: { endpoint: string; columns: Array<Pick<ScreenTableColumn, 'key' | 'label' | 'renderKind'>> }
  /** Domain control supplies row/form context; keep compiled guards, omit generic toolbar. */
  surfaceOnly?: boolean
  requiresExpectedVersion?: boolean
  requiresIdempotencyKey?: boolean
  responseAdapter?: 'resource.v1'
  resultNavigationRoute?: string
  inputPrefill?: 'entity'
  key: string
  label: string
  kind?: 'primary' | 'secondary' | 'danger' | 'workflow'
  /** Name im Action Registry der Anwendung, zum Beispiel `tour.create`. */
  command?: string
  /** UI-Bedingung oder Policy-Pfad. Fachregeln bleiben in der Anwendung. */
  enabledWhen?: ScreenCondition
  permission?: string
  disabled?: boolean
  // Action Runtime (Phase 026)
  /** Versioned capability identifier checked by MCP before agent execution. */
  domainCommand?: string
  commandEndpoint?: string
  /** Versioned transport only; domain authorization/approvals remain server-side. */
  commandBinding?: {
    adapter: 'docflow.v1'
    command: 'update' | 'release' | 'post' | 'reverse' | 'convert' | 'approval_request' | 'approval_decide' | 'confirm' | 'store'
      | 'strecke_bestaetigen' | 'quelle_uebernehmen' | 'position_korrigieren' | 'psm.sachkunde_vorlage'
    preview: boolean
    defaults?: Record<string, unknown>
    stateAction?: string
  } | {
    adapter: 'harvest.control.v1'
    command: 'create_rule' | 'approve_rule' | 'revoke_rule' | 'bind_rule' | 'attest' | 'calculate' | 'approve_calculation' | 'release'
    preview: false
    defaults?: Record<string, unknown>
    stateAction?: string
  }
  /** Navigates instead of mutating. Placeholders: {entity_id}, {business_partner_id}. */
  navigationRoute?: string
  /** Eingaben, die die Aktion braucht — deklarativ, vom Mask-Builder gezeichnet. */
  inputFields?: ScreenActionInputField[]
  /** Opens an existing human input flow; submitEndpoint is documentation, never auto-dispatched. */
  inputFlow?: { kind: 'humanForm'; submitEndpoint: string; method: 'POST' | 'PUT' | 'PATCH' | 'DELETE'; projectPermission?: boolean }
  stubReason?: string
  /**
   * Wirkt nur in der Maske (kein Fachbefehl, keine Serveraenderung): Eingabe leeren, woandershin fuehren,
   * drucken, herunterladen (lesend), in den Bearbeitungsmodus wechseln, neu laden oder eine Ansicht oeffnen.
   * CLI und MCP lesen dieselben Daten ueber die Datenquellen der Maske.
   */
  localEffect?: 'form_reset' | 'navigation' | 'print' | 'download' | 'edit_mode' | 'refresh' | 'view' | 'load_row'
  /** Read-only server-produced file; never a domain write command. */
  /** Lese-Download; `{entity_id}` im Weg setzt die Objektseite ein. PDF kommt base64-codiert (`contentEncoding`). */
  download?: {
    endpoint: string
    contentField: string
    filenameField: string
    mediaType: 'text/csv;charset=utf-8' | 'application/pdf'
    contentEncoding?: 'base64'
  }
  method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  requiresConfirmation?: boolean
  dangerLevel?: ActionDangerLevel
  idempotencyKey?: string
  auditReasonRequired?: boolean
  humanApprovalRequired?: boolean
  forbiddenForAgents?: boolean
  /** Visual work zone. Defaults to the header for backwards compatibility. */
  zone?: ScreenActionZone
  /** Declarative, screen-local shortcut such as Ctrl+S, Ctrl+P, Escape or F4. */
  keyboardShortcut?: string
}

/** Agent-readable contract for a single screen.
 *  Derived from ScreenDefinition but explicitly versioned for AI consumers. */
export interface AgentMaskContract {
  screenId: string
  domain: ScreenDomain
  schemaVersion: number
  contractVersion: 1
  businessPurpose: string
  primaryEntity: string
  readableFields: string[]
  editableFields: string[]
  sensitiveFields: string[]
  availableActions: Array<{
    key: string
    label: string
    dangerLevel: ActionDangerLevel
    requiresHumanApproval: boolean
    requiresConfirmation: boolean
    permission?: string
  }>
  validationRules: Array<{
    fieldKey: string
    rule: string
    severity: 'blocking' | 'warning' | 'info'
  }>
  workflowRules: Array<{
    fromStatus: string
    toStatus: string
    requiredActions: string[]
    blockedBy?: string[]
  }>
  auditRequirements: Array<{
    actionKey: string
    requiresReason: boolean
    requiresEvidence: boolean
  }>
  recommendedAgentTasks: string[]
  forbiddenAgentTasks: string[]
  testSelectors: Record<string, string>
  examplePrompts: string[]
}

export interface ScreenTabDefinition {
  key: string
  label: string
  lazy?: boolean
  keepAlive?: boolean
  /** Durchgehende Seite: Abschnitt startet zugeklappt (seltene Angaben); oeffnet per Klick, Sprung oder Fehlerhinweis. */
  collapsed?: boolean
  fields?: ScreenFieldDefinition[]
  tables?: ScreenTableDefinition[]
  dataSourceKeys?: string[]
}

export type ScreenSummaryFacetKind = 'identity' | 'status' | 'kpi' | 'contact'

export interface ScreenSummaryItem {
  key: string
  label: string
  value: string | number | boolean | null
  /** Fiori-artige Header-Facet; ohne kind bleibt die Karten-Summary. */
  kind?: ScreenSummaryFacetKind
  tone?: 'neutral' | 'success' | 'warning' | 'danger'
  details?: {
    components?: Array<{
      key: string
      label?: string
      value?: string | number | boolean | null
      co2e_kg?: number
      source_ref?: string
      source?: string
    }>
  }
}

export interface ScreenWorkflowDefinition {
  processKey?: string
  status?: string
  nextActionKey?: string
  auditRequired?: boolean
  evidenceRequired?: boolean
  /**
   * FSX-030 — Prozessband (Ebene 1).
   *
   * Die geordneten Phasen des Prozesses, wie sie in der Belegmaske als
   * kompakte Leiste erscheinen. Reine Prozessdefinition (FSX-003 Fall 1):
   * Bezeichner sind statisch, der *aktuelle* Stand kommt aus dem
   * WorkflowState, nie von hier.
   *
   * Fehlt die Angabe, rendert die Maske kein Band — und zwar sichtbar
   * nichts statt eines Platzhalters mit internem Schluessel.
   */
  phases?: Array<{
    /** Stabiler Schluessel, passend zu WorkflowStatusInfo.currentStatus. */
    key: string
    /** Fachliche Bezeichnung. Deutsch, ohne interne Kuerzel. */
    label: string
  }>
  /**
   * FSX-030/FSX-010 — Belegbindung.
   *
   * Belegart, unter der diese Maske ihren Vorgang sucht und anlegt. Erst
   * damit kann eine Maske fragen "gibt es zu diesem Beleg schon einen Fall?",
   * ohne dass jede Maske den Prozessschluessel selbst verdrahtet.
   */
  documentType?: string
}

/** Worklist-Kachel eines cockpit-Workspaces (UIX-061). */
export interface ScreenTileDefinition {
  key: string
  label: string
  /** Ziel-Maske; das Backend loest targetRoute daraus auf. */
  targetScreenId: string
  /** Vom Backend aufgeloeste Listen-Route (Omnibox-Routen-Bruecke). */
  targetRoute?: string
  /** Query-Filter, die beim Navigieren angehaengt werden. */
  targetFilters?: Record<string, string>
  /** Optionaler Zaehler-Endpoint (count_only); fehlt → reine Navigations-Kachel. */
  countEndpoint?: string
  tone?: 'neutral' | 'warning' | 'danger'
}

/** Saison-Profil: sortiert Kacheln im aktiven Fenster um (kein Inhaltswechsel). */
export interface ScreenSeasonProfile {
  activeFrom?: string
  activeTo?: string
  tileOrderOverride?: string[]
}

export type ScreenCalendarView = 'month' | 'week' | 'agenda'

export interface ScreenCalendarLayerDefinition {
  key: 'finanzen' | 'fristen' | 'crm' | 'logistik' | 'personal' | 'saison'
  label: string
  defaultVisible?: boolean
}

/** Planungskalender-Primitive (UIX-063): Zeitprojektion aus Read-Models. */
export interface ScreenCalendarDefinition {
  endpoint: string
  reprojectEndpoint?: string
  icsTokenEndpoint?: string
  defaultView?: ScreenCalendarView
  deadlineBandDays?: number
  layers: ScreenCalendarLayerDefinition[]
}

export type ScreenTwinMetricKind = 'percent' | 'number' | 'flag' | 'status'

export interface ScreenTwinMetricDefinition {
  key: string
  label: string
  kind: ScreenTwinMetricKind
  warnAbove?: number
}

/** Twin-Panel-Primitive (UIX-081): physische Belegungsansicht aus Read-Model. */
export interface ScreenTwinDefinition {
  endpoint: string
  planId?: string
  cacheTtlSeconds?: number
  activateRouteTemplate?: string
  activateScreenId?: string
  metrics?: ScreenTwinMetricDefinition[]
}

const CONTEXT_RAIL_SECTIONS: ScreenContextRailSection[] = ['audit', 'workflow', 'copilot', 'collab']

export function resolveContextRailSections(
  contextRail: ScreenContextRail = 'combined',
  explicitSections?: ScreenContextRailSection[],
): ScreenContextRailSection[] {
  if (explicitSections && explicitSections.length > 0) {
    const seen = new Set<ScreenContextRailSection>()
    return explicitSections.filter((section) => {
      if (!CONTEXT_RAIL_SECTIONS.includes(section) || seen.has(section)) return false
      seen.add(section)
      return true
    })
  }
  if (contextRail === 'none') return []
  if (contextRail === 'audit') return ['audit']
  if (contextRail === 'workflow') return ['workflow']
  if (contextRail === 'copilot') return ['copilot']
  return ['workflow', 'audit', 'copilot']
}

export interface ScreenSourceProposals {
  /** Key in the current form payload containing the typed draft context. */
  contextKey: string
}

/** UIX-091: Verweis auf eine deklarative Prozesskette, ohne Instanzfortschritt. */
export interface ScreenProcessChainRef {
  chainId: string
  stepKey: string
}

export interface ScreenProcessChainStep {
  key: string
  label: string
  screenId: string
  routePath?: string
}

export interface ScreenProcessChainCatalogEntry {
  label: string
  steps: ScreenProcessChainStep[]
}

/** Immutable origin template. The full edited candidate has its own Studio revision. */
export interface DocumentScreenVariantRef {
  family: 'beleg'
  baseVersion: string
  baseHash: string
  variantId: string
  variantVersion: string
  variantHash: string
  materializedHash: string
}

/** Provenance of a non-document mask family; it is not an authorization. */
export interface MaskScreenVariantRef extends Omit<DocumentScreenVariantRef, 'family'> {
  family: string
}

export interface ListPreset {
  key: string
  label: string
  field: string
  kind: 'choice' | 'date' | 'actor'
  options: { value: string; label: string }[]
  completionField?: string
  completionValue?: string
  completionValues?: string[]
}

export interface ListExperience {
  /** View context only; never grants permissions or filters business records. */
  roleFocus?: { options: { key: string; label: string; description?: string; insightLineKeys?: string[] }[]; defaultKey?: string }
  presets?: ListPreset[]
  /** Filter taken over from the address bar (jump from another mask); exact match on ``field``. */
  urlFilters?: { param: string; field: string; label: string; labelParam?: string }[]
  searchFields: string[]
  aggregates: { key: string; label: string; kind?: 'count' | 'sum'; field?: string; format?: 'currency'; currencyField?: string; conditions: { field: string; op: 'eq' | 'neq'; value: string }[] }[]
  export: { filenamePrefix: string; delimiter: ';'; columns: { key: string; label: string }[] }
  workflowResume?: { resumeNodeId: string; businessStatus: string; actionLabelPrefix: string; createScreen: string; detailScreen: string }
  notice?: { aggregate: string; text: string }
  insightLines?: { key?: string; label: string; variants: { when?: { aggregate: string; op: 'gt'; value: number }; text: string }[] }[]
}

export interface ScreenDefinition {
  flowSpineCatalog?: { enabled: true; warmWorkspaces: boolean }
  flowSpineWorkspace?: { processKey: string }
  listExperience?: ListExperience
  documentVariant?: DocumentScreenVariantRef
  maskVariant?: MaskScreenVariantRef
  /** Declared native creation; new/neu are never fetched as entity IDs. */
  creation?: {
    adapter?: 'docflow.create.v1'
    requiresIdempotencyKey?: boolean
    fields?: ScreenFieldDefinition[]
    dataSources?: ScreenDataSource[]
    endpoint: string
    permission: string
    detailRoute: string
    cancelRoute?: string
    defaults?: Record<string, unknown>
    /** Key of the created entity id in the POST response (default `id`). */
    responseIdKey?: string
    /** Wrap the flat form payload as `{ [payloadEnvelope]: payload }` (e.g. Training `data`). */
    payloadEnvelope?: string
    /**
     * POSTed once when the form opens; returned keys that are creation fields prefill the form, read-only ones only
     * for display (e.g. the reserved document number - the server binds it on create, it is never sent).
     */
    prefillEndpoint?: string
    /**
     * Optional arrangement of `fields` by key: `fields` on top, then registers (first one open). `fields` stays the
     * complete list of inputs; a key missing here is not drawn (e.g. a system field the server fills).
     */
    layout?: { fields: string[]; tabs: Array<{ key: string; label: string; fields: string[]; collapsed?: boolean }> }
  }
  creationContext?: { screen_id: string; definition_hash: string }
  schemaVersion: 1
  id: string
  /** Canonical native binding of a server-validated tenant Studio clone. */
  baseScreenId?: string
  domain: ScreenDomain
  mode: ScreenMode
  title: string
  subtitle?: string
  /**
   * Feld, dessen Wert den Beleg benennt (z. B. `invoice_number`). Hat der Beleg
   * einen Wert, wird er zum `h1` und `title` zur Kennzeile darüber.
   */
  identityField?: string
  permissions?: string[]
  adapter?: {
    type: ScreenAdapterType
    sourceId?: string
    temporary: boolean
    deprecationTarget?: string
  }
  summaryEndpoint?: string
  summary?: ScreenSummaryItem[]
  dataSources?: ScreenDataSource[]
  /** Registered scalar fields selected from the secured entity GET response. */
  entityProjection?: Record<string, string>
  fields?: ScreenFieldDefinition[]
  tabs?: ScreenTabDefinition[]
  tables?: ScreenTableDefinition[]
  tiles?: ScreenTileDefinition[]
  calendar?: ScreenCalendarDefinition
  sourceProposals?: ScreenSourceProposals
  /** Registrierte Spezialkomponente; derzeit nur `disposition_board`. */
  specialized?: ScreenSpecializedComponent
  twin?: ScreenTwinDefinition
  processChain?: ScreenProcessChainRef
  processChains?: Record<string, ScreenProcessChainCatalogEntry>
  voice?: {
    enabled?: boolean
    provider?: ScreenVoiceProvider
  }
  seasonProfile?: ScreenSeasonProfile
  actions?: ScreenActionDefinition[]
  interaction?: {
    /** ERP desktop flow: Enter advances to the next eligible form control. */
    enterMovesFocus?: boolean
  }
  workflow?: ScreenWorkflowDefinition
  noWorkflowReason?: string
  noProcessChainReason?: string
  layout?: {
    scrollPolicy?: import("./scroll-policy").ScrollPolicy
    preferredMode?: ScreenLayoutMode
    mobileMode?: ScreenLayoutMode
    touchTargetPx?: number
    floorplan?: ScreenFloorplan
    columnNavigation?: ScreenColumnNavigation
    sectionNavigation?: ScreenSectionNavigation
    density?: ScreenDensity
    contextRail?: ScreenContextRail
    contextRailSections?: ScreenContextRailSection[]
    tableProfile?: ScreenTableProfile
    summaryPlacement?: ScreenSummaryPlacement
    /** `afterFields`: Status folgt den Eingaben. Voreinstellung bleibt vor den Feldern. */
    statusPlacement?: 'beforeFields' | 'afterFields'
    stickyHeader?: boolean
    stickyFooter?: boolean
  }
  performance?: {
    initialPayloadBudgetKb?: number
    requiresLazyTabs?: boolean
    requiresVirtualTables?: boolean
    lookupMinChars?: number
    bundleGroup?: string
  }
  /** Authoring metadata; the separate generated agent-contract endpoint returns the full contract. */
  agentContract?: Partial<AgentMaskContract>
}

export function validateMaskVariantBinding(screen: Pick<ScreenDefinition, 'maskVariant' | 'documentVariant'>): string[] {
  const errors: string[] = []
  if (screen.maskVariant !== undefined) {
    const binding = screen.maskVariant
    const version = /^[1-9][0-9]*\.[0-9]+\.[0-9]+$/
    const hash = /^[0-9a-f]{64}$/
    if (!binding || typeof binding.family !== 'string' || !/^[a-z][a-z0-9-]{1,40}$/.test(binding.family)
      || binding.family === 'beleg' || typeof binding.variantId !== 'string' || !binding.variantId.trim()
      || typeof binding.baseVersion !== 'string' || !version.test(binding.baseVersion)
      || typeof binding.variantVersion !== 'string' || !version.test(binding.variantVersion)
      || ![binding.baseHash, binding.variantHash, binding.materializedHash].every(value => typeof value === 'string' && hash.test(value))) {
      errors.push('maskVariant requires an exact valid base and variant binding')
    }
  }
  if (screen.documentVariant !== undefined && screen.maskVariant !== undefined) {
    errors.push('documentVariant and maskVariant cannot both be present')
  }
  return errors
}

export function validateScreenDefinition(screen: ScreenDefinition): string[] {
  const errors: string[] = []
  const scroll = screen.layout?.scrollPolicy
  if (scroll !== undefined && (!scroll || !["page", "table", "content", "dialog", "activeTab"].includes(scroll.verticalOwner)
    || scroll.preventNestedScroll !== true || scroll.fallback !== "page"
    || !["none", "tableOnly"].includes(scroll.horizontalScroll)
    || typeof scroll.preserveScrollPosition !== "boolean" || typeof scroll.stickyTableHeader !== "boolean"
    || (scroll.ownerKey !== undefined && (typeof scroll.ownerKey !== "string" || !scroll.ownerKey.trim()))
    || (scroll.verticalOwner === "table" && !screen.tables?.some(t => !scroll.ownerKey || t.key === scroll.ownerKey)))) {
    errors.push("layout.scrollPolicy is invalid")
  }
  if (!validTextFileDefinitions(screen)) errors.push('fileContent is invalid')

  const validFieldSizes = new Set<ScreenFieldSize>(['micro', 'xs', 'sm', 'md', 'lg', 'xl', 'wide', 'full', 'adaptive'])
  const validateFieldSizes = (fields: ScreenFieldDefinition[]): void => {
    for (const field of fields) {
      if (field.fieldSize !== undefined && !validFieldSizes.has(field.fieldSize)) {
        errors.push(`field ${field.key} has invalid fieldSize: ${String(field.fieldSize)}`)
      }
      validateFieldSizes(field.rowFields ?? [])
      validateFieldSizes(field.createFields ?? [])
    }
  }
  validateFieldSizes([
    ...(screen.fields ?? []),
    ...(screen.tabs ?? []).flatMap((tab) => tab.fields ?? []),
    ...(screen.actions ?? []).flatMap((action) => action.inputFields ?? []),
  ])

  if (screen.schemaVersion !== 1) errors.push('schemaVersion must be 1')
  if (!screen.id) errors.push('id is required')
  if (!screen.domain) errors.push('domain is required')
  if (!screen.mode) errors.push('mode is required')
  if (screen.documentVariant !== undefined) {
    const binding = screen.documentVariant
    const version = /^[1-9][0-9]*\.[0-9]+\.[0-9]+$/
    const hash = /^[0-9a-f]{64}$/
    if (!binding || binding.family !== 'beleg' || typeof binding.variantId !== 'string' || !binding.variantId.trim()
      || !version.test(binding.baseVersion) || !version.test(binding.variantVersion)
      || ![binding.baseHash, binding.variantHash, binding.materializedHash].every(value => hash.test(value))) {
      errors.push('documentVariant requires an exact valid base and variant binding')
    }
  }
  errors.push(...validateMaskVariantBinding(screen))
  if (!screen.title) errors.push('title is required')
  errors.push(...computedDefinitionErrors(screen))

  const surfaceScreenId = screen.id?.startsWith('tenant/') ? screen.baseScreenId : screen.id

  for (const action of screen.actions ?? []) {
    if (action.surfaceOnly !== undefined && (typeof action.surfaceOnly !== 'boolean'
      || (action.surfaceOnly && (!['intake', 'weighing', 'finance_workbench', 'feed_workbench', 'admin_workbench', 'agrar_workbench', 'lager_workbench', 'pricing_workbench', 'fleet_workbench', 'pos_workbench'].includes(screen.specialized?.type ?? '') || (action.zone && action.zone !== 'header'))))) errors.push('surfaceOnly requires a registered domain action')
  }
  if (screen.flowSpineWorkspace !== undefined) {
    const key = screen.flowSpineWorkspace.processKey
    const keys = ['order-to-cash', 'procure-to-pay', 'inventory-to-settlement', 'harvest-to-settlement', 'contract-to-settlement', 'complaint-to-resolution', 'service-to-customer', 'finance-to-close', 'compliance-to-report']
    if (!keys.includes(key) || surfaceScreenId !== `workflow/flow-spine-${key}` || screen.mode !== 'cockpit') errors.push('flowSpineWorkspace is invalid')
  }
  if (screen.flowSpineCatalog !== undefined) {
    const c = screen.flowSpineCatalog
    if (!c || typeof c !== 'object' || c.enabled !== true || typeof c.warmWorkspaces !== 'boolean'
      || Object.keys(c).some(key => !['enabled', 'warmWorkspaces'].includes(key))
      || screen.id !== 'workflow/flow-spine-studio' || screen.mode !== 'cockpit') {
      errors.push('flowSpineCatalog is invalid')
    }
  }
  if (screen.listExperience !== undefined) {
    const x = screen.listExperience
    const str = (v: unknown): v is string => typeof v === 'string' && v.length > 0 && v.length <= 200
    const arr = (v: unknown): v is unknown[] => Array.isArray(v) && v.length <= 100
    const key = (v: unknown): v is string => str(v) && !['__proto__', 'prototype', 'constructor'].includes(v.toLowerCase())
    const obj = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
    let valid = obj(x) && arr(x.searchFields) && x.searchFields.length > 0 && x.searchFields.every(key)
      && arr(x.aggregates) && x.aggregates.every(a => obj(a) && key(a.key) && str(a.label) && (a.kind === undefined || ['count', 'sum'].includes(a.kind)) && (a.kind !== 'sum' || key(a.field)) && (a.field === undefined || a.kind === 'sum') && (a.currencyField === undefined || (a.kind === 'sum' && key(a.currencyField))) && (a.format === undefined || (a.kind === 'sum' && a.format === 'currency')) && arr(a.conditions) && a.conditions.every(c => obj(c) && key(c.field) && ['eq', 'neq'].includes(c.op) && typeof c.value === 'string' && c.value.length <= 200))
      && obj(x.export) && str(x.export.filenamePrefix) && x.export.delimiter === ';' && arr(x.export.columns) && x.export.columns.length > 0 && x.export.columns.every(c => obj(c) && key(c.key) && str(c.label))
      && (x.workflowResume === undefined || (obj(x.workflowResume) && [x.workflowResume.resumeNodeId, x.workflowResume.businessStatus, x.workflowResume.actionLabelPrefix, x.workflowResume.createScreen, x.workflowResume.detailScreen].every(str)))
    if (valid) {
      const keys = new Set(x.aggregates.map(a => a.key))
      valid = keys.size === x.aggregates.length && new Set(x.searchFields).size === x.searchFields.length && new Set(x.export.columns.map(c => c.key)).size === x.export.columns.length && (!x.notice || (obj(x.notice) && keys.has(x.notice.aggregate) && str(x.notice.text)))
        && (!x.insightLines || (arr(x.insightLines) && x.insightLines.every(line => obj(line) && str(line.label) && arr(line.variants) && line.variants.every(v => obj(v) && str(v.text) && (!v.when || (obj(v.when) && keys.has(v.when.aggregate) && v.when.op === 'gt' && typeof v.when.value === 'number' && Number.isFinite(v.when.value)))))))
    }
    if (valid && x.presets !== undefined) {
      valid = Array.isArray(x.presets) && x.presets.length <= 8
        && x.presets.every(p => obj(p) && key(p.key) && str(p.label) && key(p.field)
          && ['choice', 'date', 'actor'].includes(p.kind)
          && Object.keys(p).every(k => ['key','label','field','kind','options','completionField','completionValue','completionValues'].includes(k))
          && Array.isArray(p.options) && p.options.length >= 2 && p.options.length <= 20
          && p.options.every(o => obj(o) && str(o.value) && str(o.label) && Object.keys(o).every(k => ['value','label'].includes(k)))
          && new Set(p.options.map(o => o.value)).size === p.options.length
          && p.options.some(o => o.value === 'all')
          && (p.kind !== 'date' || p.options.every(o => ['all','today','week','overdue'].includes(o.value)))
          && (p.kind !== 'actor' || p.options.every(o => ['all','mine'].includes(o.value)))
          && (p.completionField === undefined || (p.kind === 'date' && key(p.completionField)))
          && (p.completionValue === undefined || str(p.completionValue))
          && (p.completionValues === undefined || (p.kind === 'date' && Array.isArray(p.completionValues) && p.completionValues.length > 0 && p.completionValues.length <= 20 && p.completionValues.every(str))))
        && new Set(x.presets.map(p => p.key)).size === x.presets.length
        && (!x.presets.length || screen.tables?.[0]?.serverPagination !== true)
    }
    if (valid && x.urlFilters !== undefined) {
      const params = Array.isArray(x.urlFilters) ? x.urlFilters.flatMap(f => obj(f) ? [f.param, ...(f.labelParam ? [f.labelParam] : [])] : []) : []
      valid = Array.isArray(x.urlFilters) && x.urlFilters.length <= 4
        && x.urlFilters.every(f => obj(f) && key(f.param) && key(f.field) && str(f.label)
          && (f.labelParam === undefined || key(f.labelParam))
          && Object.keys(f).every(k => ['param', 'field', 'label', 'labelParam'].includes(k)))
        && new Set(params).size === params.length
    }
    const columns = new Set((screen.tables?.[0]?.columns ?? []).map(column => column.key))
    if (valid) valid = screen.mode === 'list' && columns.size > 0
      && [...(x.presets ?? []).flatMap(p => [p.field, ...(p.completionField ? [p.completionField] : [])]), ...x.searchFields, ...x.export.columns.map(column => column.key), ...x.aggregates.flatMap(a => [...a.conditions.map(c => c.field), ...(a.field ? [a.field] : []), ...(a.currencyField ? [a.currencyField] : [])])].every(field => columns.has(field))
    if (valid && x.roleFocus !== undefined) {
      const focus = x.roleFocus
      const insightKeys = (x.insightLines ?? []).map(line => line.key)
      valid = obj(focus) && Object.keys(focus).every(k => ['options', 'defaultKey'].includes(k))
        && Array.isArray(focus.options) && focus.options.length >= 1 && focus.options.length <= 8
        && insightKeys.every(key) && new Set(insightKeys).size === insightKeys.length
        && focus.options.every(option => obj(option) && key(option.key) && str(option.label)
          && Object.keys(option).every(k => ['key','label','description','insightLineKeys'].includes(k))
          && (option.description === undefined || str(option.description))
          && (option.insightLineKeys === undefined || arr(option.insightLineKeys)
            && option.insightLineKeys.every(k => key(k) && insightKeys.includes(k))
            && new Set(option.insightLineKeys).size === option.insightLineKeys.length))
        && new Set(focus.options.map(option => option.key)).size === focus.options.length
        && focus.options.some(option => option.key === (focus.defaultKey ?? 'all'))
    }
    if (!valid) errors.push('listExperience is invalid')
  }


  if (screen.layout?.columnNavigation && screen.layout.columnNavigation !== 'single'
      && screen.layout.floorplan && FLOORPLAN_RULES[screen.layout.floorplan]?.allowsColumns === false) {
    errors.push('layout.columnNavigation is not supported for this floorplan')
  }
  if (screen.layout?.columnNavigation && !['single', 'listDetail', 'listDetailDetail'].includes(screen.layout.columnNavigation)) {
    errors.push('layout.columnNavigation is invalid')
  }
  const sectionNavigation = screen.layout?.sectionNavigation
  if (sectionNavigation && !['tabs', 'anchors'].includes(sectionNavigation)) {
    errors.push(`layout.sectionNavigation is invalid: ${sectionNavigation}`)
  }
  if (sectionNavigation === 'anchors') {
    if (screen.layout?.floorplan && !FLOORPLAN_RULES[screen.layout.floorplan]?.allowsSectionAnchors) {
      errors.push('layout.sectionNavigation=anchors is only supported for objectPage and transaction')
    }
    if (screen.layout?.columnNavigation && screen.layout.columnNavigation !== 'single') {
      errors.push('layout.sectionNavigation=anchors requires columnNavigation=single')
    }
  }
  if (screen.layout?.floorplan && !(screen.layout.floorplan in FLOORPLAN_RULES)) {
    errors.push(`layout.floorplan is invalid: ${screen.layout.floorplan}`)
  }
  if (screen.layout?.density && !['comfortable', 'compact', 'expertDense'].includes(screen.layout.density)) {
    errors.push(`layout.density is invalid: ${screen.layout.density}`)
  }
  if (screen.layout?.contextRail && !['none', 'audit', 'copilot', 'workflow', 'combined'].includes(screen.layout.contextRail)) {
    errors.push(`layout.contextRail is invalid: ${screen.layout.contextRail}`)
  }
  for (const section of screen.layout?.contextRailSections ?? []) {
    if (!CONTEXT_RAIL_SECTIONS.includes(section)) {
      errors.push(`layout.contextRailSections contains invalid section: ${section}`)
    }
  }
  if (screen.layout?.tableProfile && !['standard', 'financial', 'inventory', 'audit'].includes(screen.layout.tableProfile)) {
    errors.push(`layout.tableProfile is invalid: ${screen.layout.tableProfile}`)
  }
  if (screen.layout?.summaryPlacement && !['header', 'footer'].includes(screen.layout.summaryPlacement)) {
    errors.push(`layout.summaryPlacement is invalid: ${screen.layout.summaryPlacement}`)
  }
  for (const item of screen.summary ?? []) {
    if (item.kind && !['identity', 'status', 'kpi', 'contact'].includes(item.kind)) {
      errors.push(`summary ${item.key} has invalid kind: ${item.kind}`)
    }
  }
  const shortcuts = new Set<string>()
  for (const action of screen.actions ?? []) {
    if (action.zone && !['header', 'footer', 'commit'].includes(action.zone)) {
      errors.push(`action ${action.key} has invalid zone: ${action.zone}`)
    }
    const shortcut = action.keyboardShortcut?.trim().toLowerCase()
    if (action.keyboardShortcut !== undefined && !shortcut) {
      errors.push(`action ${action.key} has an empty keyboardShortcut`)
    } else if (shortcut && shortcuts.has(shortcut)) {
      errors.push(`keyboardShortcut is duplicated: ${action.keyboardShortcut}`)
    } else if (shortcut) {
      shortcuts.add(shortcut)
    }
  }
  if (screen.twin && !screen.twin.endpoint) {
    errors.push('twin.endpoint is required')
  }
  if (screen.specialized) {
    if (!['disposition_board', 'intake', 'weighing', 'finance_workbench', 'feed_workbench', 'admin_workbench', 'agrar_workbench', 'lager_workbench', 'pricing_workbench', 'fleet_workbench', 'pos_workbench'].includes(screen.specialized.type)) {
      errors.push(`specialized.type is invalid: ${String(screen.specialized.type)}`)
    }
    const nativeBindings: Record<string, string[]> = {
      intake: ['annahme/lkw-registrierung', 'annahme/qualitaets-check', 'annahme/warteschlange', 'annahme/rohware'],
      finance_workbench: ['finance/bank-abgleich', 'mahnwesen/mahnlauf'],
      admin_workbench: [
        'admin/webhooks-liste',
        'admin/control-center',
        'admin/control-center/agent-ops',
        'admin/control-center/superglue',
        'admin/GapPipelineConsole',
        'admin/agenten-integration',
        'admin/postfaecher-anmeldung-rueckruf',
        'admin/screen-studio',
        'admin/setup',
        'admin/setup/dms-integration',
        'admin/voice-channel',
        'admin/vordruck-editor',
        'studio/workspace-composition-preview',
      ],
      feed_workbench: ['futtermittel/rationseditor', 'futtermittel/rationsoptimierung', 'portal/rationsoptimierung', 'futtermittel/fuetterungsdokumentation-mobil'],
      weighing: ['waage/liste', 'waage/neu', 'waage/waagen-liste', 'waage/wiegungen', 'waage/wiegungen-liste'],
      agrar_workbench: ['agrar/kunden-schlagkartei', 'agrar/milchvieh-karte', 'agrar/ernte-annahme-erfassung', 'annahme/abrechnung'],
      lager_workbench: ['lager/materialfluss'],
      pricing_workbench: ['konditionen/konditionssystem'],
      fleet_workbench: ['fuhrpark/fahrzeug-vertiefung'],
      pos_workbench: ['pos/terminal', 'pos/customer-display'],
    }
    const allowed = nativeBindings[screen.specialized.type]
    if (allowed && (!surfaceScreenId || !allowed.includes(surfaceScreenId) || screen.specialized.id !== surfaceScreenId)) errors.push('specialized native binding is invalid')
    if (!screen.specialized.id?.trim()) {
      errors.push('specialized.id is required')
    }
  }
  if (screen.processChain) {
    if (!screen.processChain.chainId?.trim()) errors.push('processChain.chainId is required')
    if (!screen.processChain.stepKey?.trim()) errors.push('processChain.stepKey is required')
  }
  for (const metric of screen.twin?.metrics ?? []) {
    if (!metric.key) errors.push('twin.metrics.key is required')
    if (!metric.label) errors.push(`twin metric ${metric.key || '<unknown>'} requires label`)
    if (!['percent', 'number', 'flag', 'status'].includes(metric.kind)) {
      errors.push(`twin metric ${metric.key || '<unknown>'} has invalid kind: ${metric.kind}`)
    }
  }

  for (const tab of screen.tabs ?? []) {
    if (!tab.key) errors.push('tab.key is required')
    if (!tab.label) errors.push(`tab ${tab.key || '<unknown>'} requires label`)
  }

  for (const table of screen.tables ?? []) {
    if (table.virtualized === true && (table.pageSize ?? 0) > 100) {
      errors.push(`table ${table.key} pageSize must stay <= 100 for generator v1`)
    }
  }

  const allTables = [...(screen.tables ?? []), ...(screen.tabs ?? []).flatMap((tab) => tab.tables ?? [])]
  for (const table of allTables) {
    const detailKeys = new Set<string>()
    for (const field of (table.rowDetail || undefined)?.fields ?? []) {
      if (!field.key?.trim() || !field.label?.trim()) {
        errors.push(`table ${table.key} rowDetail field requires key and label`)
      } else if (detailKeys.has(field.key)) {
        errors.push(`table ${table.key} rowDetail field is duplicated: ${field.key}`)
      } else {
        detailKeys.add(field.key)
      }
    }
  }

  if (screen.identityField !== undefined) {
    const fieldKeys = new Set([
      ...(screen.fields ?? []).map((field) => field.key),
      ...(screen.tabs ?? []).flatMap((tab) => (tab.fields ?? []).map((field) => field.key)),
    ])
    if (!fieldKeys.has(screen.identityField)) {
      errors.push(`identityField ${screen.identityField} is not a declared field`)
    }
  }

  if (screen.entityProjection !== undefined) {
    const projection = screen.entityProjection
    const entries = projection && typeof projection === 'object' && !Array.isArray(projection)
      ? Object.entries(projection) : []
    const safeSegment = /^[A-Za-z][A-Za-z0-9_]{0,63}$/
    const forbidden = new Set(['__proto__', 'prototype', 'constructor', '__class__', '__dict__', '__globals__'])
    const fields = new Set([
      ...(screen.fields ?? []).map((field) => field.key),
      ...(screen.tabs ?? []).flatMap((tab) => (tab.fields ?? []).map((field) => field.key)),
    ])
    if (!entries.length || entries.length > 64 || !Object.prototype.hasOwnProperty.call(projection, 'id')) {
      errors.push('entityProjection requires a bounded id mapping')
    }
    const entitySources = (screen.dataSources ?? []).filter((source) => source.key === 'entity')
    if (entitySources.length !== 1 || (entitySources[0]?.method ?? 'GET') !== 'GET') {
      errors.push('entityProjection requires one declared entity GET source')
    }
    for (const [key, path] of entries) {
      const segments = typeof path === 'string' ? path.split('.') : []
      if (!safeSegment.test(key) || forbidden.has(key.toLowerCase()) || !fields.has(key)
        || !segments.length || segments.length > 8
        || segments.some((segment) => !safeSegment.test(segment) || forbidden.has(segment.toLowerCase()))) {
        errors.push(`entityProjection has an invalid field or path: ${key}`)
      }
    }
  }

  return errors
}
