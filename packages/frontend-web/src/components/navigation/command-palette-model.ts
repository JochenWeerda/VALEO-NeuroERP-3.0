import type { ComponentType } from 'react'
import {
  AlertCircle,
  BarChart3,
  BookOpen,
  Calculator,
  Calendar,
  CheckSquare,
  ClipboardList,
  CreditCard,
  Database,
  Euro,
  FileText,
  HelpCircle,
  Landmark,
  LayoutDashboard,
  Leaf,
  Monitor,
  Package,
  QrCode,
  ReceiptText,
  RefreshCw,
  Scale,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Sprout,
  Target,
  Tractor,
  Truck,
  Upload,
  Users,
  Warehouse,
  Zap,
} from 'lucide-react'
import { ACTION_SHORTCUTS } from '@/app/navigation/action-shortcuts'
import { AI_SHORTCUTS } from '@/app/navigation/ai-shortcuts'
import type { NavigationShortcut } from '@/app/navigation/types'
import type { MaskRegistryEntry, OmniboxCatalogEntry } from '@/lib/api/mask-registry'
import {
  WORKSPACE_FACHAKTIONEN,
  authorizeFachaktionen,
  mapFachaktionToCommand,
  type TypedFachaktion,
} from '@/workspace'

export interface PaletteCommand {
  id: string
  label: string
  keywords: string[]
  icon: ComponentType<{ className?: string }>
  actionId: string
  actionParams?: Record<string, unknown>
  category: string
  shortcut?: string
  hint?: string
  mcp?: {
    intent: string
    businessDomain: string
    requiredScopes?: string[]
  }
}

interface BuildPaletteCommandsOptions {
  agrarEnabled: boolean
  navigationShortcuts: NavigationShortcut[]
  maskRegistry?: MaskRegistryEntry[]
  /** Session-Scopes; fehlt der Wert, bleibt der Client-Filter aus (Server autorisiert). */
  userScopes?: string[]
  typedFachaktionen?: TypedFachaktion[]
}

const BASE_COMMANDS: PaletteCommand[] = [
  // ── Verkauf ────────────────────────────────────────────────────────────────
  {
    id: 'nav-verkaufsauftraege',
    label: 'Verkaufsaufträge',
    keywords: ['auftrag', 'aufträge', 'sales', 'order', 'so'],
    icon: ShoppingCart,
    category: 'Verkauf',
    actionId: 'nav-verkaufsauftraege',
    actionParams: { path: '/verkauf/auftraege' },
    mcp: { intent: 'navigate', businessDomain: 'sales' },
  },
  {
    id: 'nav-angebote',
    label: 'Angebote',
    keywords: ['angebot', 'angebote', 'quote', 'offert'],
    icon: FileText,
    category: 'Verkauf',
    actionId: 'nav-angebote',
    actionParams: { path: '/verkauf/angebote' },
    mcp: { intent: 'navigate', businessDomain: 'sales' },
  },
  {
    id: 'nav-lieferscheine',
    label: 'Lieferscheine',
    keywords: ['lieferschein', 'lieferung', 'delivery'],
    icon: Truck,
    category: 'Verkauf',
    actionId: 'nav-lieferscheine',
    actionParams: { path: '/verkauf/lieferschein-erfassung' },
    mcp: { intent: 'navigate', businessDomain: 'sales' },
  },
  {
    id: 'nav-rechnungen',
    label: 'Rechnungen',
    keywords: ['rechnung', 'rechnungen', 'invoice', 'faktura', 'ausgangsrechnungen'],
    icon: FileText,
    category: 'Verkauf',
    actionId: 'nav-rechnungen',
    actionParams: { path: '/verkauf/rechnungen' },
    mcp: { intent: 'navigate', businessDomain: 'sales' },
  },
  {
    id: 'nav-kunden-verkauf',
    label: 'Kunden',
    keywords: ['kunden', 'kunde', 'customer', 'crm'],
    icon: Users,
    category: 'Verkauf',
    actionId: 'nav-kunden-verkauf',
    actionParams: { path: '/verkauf/kunden-liste' },
    mcp: { intent: 'navigate', businessDomain: 'sales' },
  },

  // ── Einkauf ────────────────────────────────────────────────────────────────
  {
    id: 'nav-rechnungseingang',
    label: 'Rechnungseingang',
    keywords: ['rechnungseingang', 'eingangsrechnung', 'kreditor', 'eingang'],
    icon: ReceiptText,
    category: 'Einkauf',
    actionId: 'nav-rechnungseingang',
    actionParams: { path: '/einkauf/rechnungseingang' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-bestellvorschlag-lager',
    label: 'Bestellvorschlag Lager',
    keywords: ['bestellvorschlag', 'lager', 'mindestbestand', 'beschaffung'],
    icon: Package,
    category: 'Einkauf',
    actionId: 'nav-bestellvorschlag-lager',
    actionParams: { path: '/einkauf/bestellvorschlag-lager' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-bestellungen',
    label: 'Bestellungen',
    keywords: ['bestellung', 'bestellungen', 'order', 'purchase'],
    icon: ClipboardList,
    category: 'Einkauf',
    actionId: 'nav-bestellungen',
    actionParams: { path: '/einkauf/bestellungen' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-lieferanten',
    label: 'Lieferanten',
    keywords: ['lieferant', 'lieferanten', 'supplier', 'vendor'],
    icon: Users,
    category: 'Einkauf',
    actionId: 'nav-lieferanten',
    actionParams: { path: '/einkauf/lieferanten' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-wareneingang',
    label: 'Wareneingang',
    keywords: ['wareneingang', 'eingang', 'annahme', 'receipt'],
    icon: Package,
    category: 'Einkauf',
    actionId: 'nav-wareneingang',
    actionParams: { path: '/einkauf/wareneingang' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-anlieferavis',
    label: 'Anlieferavis',
    keywords: ['anlieferavis', 'avis', 'anlieferung', 'lieferschein avis'],
    icon: Truck,
    category: 'Einkauf',
    actionId: 'nav-anlieferavis',
    actionParams: { path: '/einkauf/anlieferavis-liste' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-auftragsbestaetigungen',
    label: 'Auftragsbestaetigungen',
    keywords: ['auftragsbestaetigungen', 'auftragsbestaetigung', 'lieferbestaetigung', 'order confirmation'],
    icon: ClipboardList,
    category: 'Einkauf',
    actionId: 'nav-auftragsbestaetigungen',
    actionParams: { path: '/einkauf/auftragsbestaetigungen' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },
  {
    id: 'nav-einkaufsanfragen',
    label: 'Einkaufsanfragen',
    keywords: ['einkaufsanfragen', 'beschaffungsanfragen', 'bedarfsanfrage', 'banf'],
    icon: ClipboardList,
    category: 'Einkauf',
    actionId: 'nav-einkaufsanfragen',
    actionParams: { path: '/einkauf/anfragen' },
    mcp: { intent: 'navigate', businessDomain: 'procurement' },
  },

  // ── Lager ──────────────────────────────────────────────────────────────────
  {
    id: 'nav-lagerbestand',
    label: 'Lagerbestand',
    keywords: ['lagerbestand', 'bestand', 'bestandsübersicht', 'inventory'],
    icon: Warehouse,
    category: 'Lager',
    actionId: 'nav-lagerbestand',
    actionParams: { path: '/lager/bestand' },
    mcp: { intent: 'navigate', businessDomain: 'inventory' },
  },
  {
    id: 'nav-einlagerung',
    label: 'Einlagerung',
    keywords: ['einlagerung', 'einlagern', 'put-away'],
    icon: Truck,
    category: 'Lager',
    actionId: 'nav-einlagerung',
    actionParams: { path: '/lager/einlagerung' },
    mcp: { intent: 'navigate', businessDomain: 'inventory' },
  },
  {
    id: 'nav-auslagerung',
    label: 'Auslagerung',
    keywords: ['auslagerung', 'auslagern', 'pick'],
    icon: Truck,
    category: 'Lager',
    actionId: 'nav-auslagerung',
    actionParams: { path: '/lager/auslagerung' },
    mcp: { intent: 'navigate', businessDomain: 'inventory' },
  },
  {
    id: 'nav-inventur',
    label: 'Inventur',
    keywords: ['inventur', 'zählung', 'stocktaking'],
    icon: Scale,
    category: 'Lager',
    actionId: 'nav-inventur',
    actionParams: { path: '/lager/inventur' },
    mcp: { intent: 'navigate', businessDomain: 'inventory' },
  },
  {
    id: 'nav-bestandskorrektur',
    label: 'Bestandskorrektur',
    keywords: ['bestandskorrektur', 'korrektur', 'adjust', 'inventory'],
    icon: Package,
    category: 'Lager',
    actionId: 'nav-bestandskorrektur',
    actionParams: { path: '/inventory/adjust' },
    mcp: { intent: 'adjust-inventory', businessDomain: 'inventory' },
  },

  {
    id: 'nav-warteschlange',
    label: 'Warteschlange',
    keywords: ['warteschlange', 'waage', 'annahme', 'lkw', 'queue', 'hof'],
    icon: Truck,
    category: 'Annahme',
    actionId: 'nav-warteschlange',
    actionParams: { path: '/annahme/warteschlange' },
    mcp: { intent: 'navigate', businessDomain: 'logistics' },
  },
  {
    id: 'nav-hofliste',
    label: 'Hofliste',
    keywords: ['hofliste', 'hof', 'yard', 'waage'],
    icon: Scale,
    category: 'Annahme',
    actionId: 'nav-hofliste',
    actionParams: { path: '/waage/hofliste' },
    mcp: { intent: 'navigate', businessDomain: 'logistics' },
  },
  {
    id: 'nav-wiegungen',
    label: 'Wiegungen',
    keywords: ['wiegung', 'wiegungen', 'wiegen', 'waage', 'wiegeschein'],
    icon: FileText,
    category: 'Annahme',
    actionId: 'nav-wiegungen',
    actionParams: { path: '/waage/wiegungen' },
    mcp: { intent: 'navigate', businessDomain: 'logistics' },
  },

  // ── Finanzen ───────────────────────────────────────────────────────────────
  {
    id: 'nav-op-kreditoren',
    label: 'Offene Posten Kreditoren',
    keywords: ['offene posten', 'op', 'kreditoren', 'verbindlichkeiten'],
    icon: Euro,
    category: 'Finanzen',
    actionId: 'nav-op-kreditoren',
    actionParams: { path: '/finance/op-kreditoren' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-op-debitoren',
    label: 'Offene Posten Debitoren',
    keywords: ['offene posten', 'op', 'debitoren', 'forderungen'],
    icon: Euro,
    category: 'Finanzen',
    actionId: 'nav-op-debitoren',
    actionParams: { path: '/finance/op-debitoren' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-mahnwesen',
    label: 'Mahnwesen',
    keywords: ['mahnung', 'mahnwesen', 'dunning', 'forderung', 'mahnvorschlag', 'mahnlauf'],
    icon: AlertCircle,
    category: 'Finanzen',
    actionId: 'nav-mahnwesen',
    actionParams: { path: '/finance/mahnwesen' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-buchungsimport',
    label: 'Buchhaltungsimport',
    keywords: ['buchungsimport', 'massenbuchung', 'massen-buchungsimport'],
    icon: Upload,
    category: 'Finanzen',
    actionId: 'nav-buchungsimport',
    actionParams: { path: '/finance/buchungsimport' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-zahlungslaeufe',
    label: 'Zahlungsläufe',
    keywords: ['zahlung', 'zahlungsläufe', 'payment', 'run'],
    icon: CreditCard,
    category: 'Finanzen',
    actionId: 'nav-zahlungslaeufe',
    actionParams: { path: '/fibu/zahlungslaeufe' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-kreditoren',
    label: 'Kreditorenbuchhaltung',
    keywords: ['kreditoren', 'kreditorenbuchhaltung', 'lieferanten op', 'offene kreditoren'],
    icon: Euro,
    category: 'Finanzen',
    actionId: 'nav-kreditoren',
    actionParams: { path: '/fibu/kreditoren' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-zahlungsvorschlaege',
    label: 'Zahlungsvorschlaege',
    keywords: ['zahlungsvorschlag', 'zahlungsvorschlaege', 'skonto vorschlag', 'zahlungsplanung'],
    icon: CreditCard,
    category: 'Finanzen',
    actionId: 'nav-zahlungsvorschlaege',
    actionParams: { path: '/fibu/zahlungsvorschlaege' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-op-verwaltung',
    label: 'OP-Verwaltung',
    keywords: ['op verwaltung', 'offene posten verwaltung', 'op-clearing', 'op sammeln'],
    icon: Euro,
    category: 'Finanzen',
    actionId: 'nav-op-verwaltung',
    actionParams: { path: '/fibu/op-verwaltung' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-fibu-offene-posten',
    label: 'Offene Posten (FIBU)',
    keywords: ['forderungsmanagement', 'fibu offene posten', 'mahnposten', 'op liste fibu'],
    icon: Euro,
    category: 'Finanzen',
    actionId: 'nav-fibu-offene-posten',
    actionParams: { path: '/fibu/offene-posten' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-buchungsjournal',
    label: 'Buchungsjournal',
    keywords: ['buchungsjournal', 'journalbuchungen', 'buchungssaetze'],
    icon: BookOpen,
    category: 'Finanzen',
    actionId: 'nav-buchungsjournal',
    actionParams: { path: '/fibu/buchungsjournal' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-fibu-hauptbuch',
    label: 'Hauptbuch',
    keywords: ['hauptbuch', 'soll haben journal', 'hauptbuch fibu'],
    icon: BookOpen,
    category: 'Finanzen',
    actionId: 'nav-fibu-hauptbuch',
    actionParams: { path: '/fibu/hauptbuch' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-schnittstelle-fibu',
    label: 'Buchungsübergabe',
    keywords: ['schnittstelle fibu', 'buchungsuebergabe', 'asc datei', 'fibu schnittstelle'],
    icon: BookOpen,
    category: 'Finanzen',
    actionId: 'nav-schnittstelle-fibu',
    actionParams: { path: '/fibu/schnittstelle-fibu' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-skonto-optimizer',
    label: 'Skonto-Optimierung',
    keywords: ['skonto', 'optimizer', 'ki', 'agent', 'zahlung', 'fälligkeit'],
    icon: Zap,
    category: 'Finanzen',
    actionId: 'nav-skonto-optimizer',
    actionParams: { path: '/finance/skonto-optimizer' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-ustva',
    label: 'USt.-Voranmeldung',
    keywords: ['ustva', 'umsatzsteuer', 'voranmeldung', 'finanzamt'],
    icon: FileText,
    category: 'Finanzen',
    actionId: 'nav-ustva',
    actionParams: { path: '/export/ustva' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-wechselkurse',
    label: 'Wechselkurse',
    keywords: ['wechselkurs', 'devisen', 'fremdwährung', 'kurs', 'ezb'],
    icon: RefreshCw,
    category: 'Finanzen',
    actionId: 'nav-wechselkurse',
    actionParams: { path: '/finance/wechselkurse' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-bilanz',
    label: 'Bilanz',
    keywords: ['bilanz', 'balance sheet', 'jahresabschluss'],
    icon: BarChart3,
    category: 'Finanzen',
    actionId: 'nav-bilanz',
    actionParams: { path: '/fibu/bilanz' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-bwa',
    label: 'BWA',
    keywords: ['bwa-auswertung', 'betriebswirtschaftliche auswertung'],
    icon: BarChart3,
    category: 'Finanzen',
    actionId: 'nav-bwa',
    actionParams: { path: '/fibu/bwa' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-guv',
    label: 'GuV',
    keywords: ['guv-rechnung', 'gewinnverlust'],
    icon: BarChart3,
    category: 'Finanzen',
    actionId: 'nav-guv',
    actionParams: { path: '/fibu/guv' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-elster-online',
    label: 'ELSTER (Online)',
    keywords: ['elster', 'elster-online', 'ustva', 'umsatzsteuer-voranmeldung'],
    icon: FileText,
    category: 'Finanzen',
    actionId: 'nav-elster-online',
    actionParams: { path: '/fibu/elster-online' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-bank-abgleich',
    label: 'Bankabgleich',
    keywords: ['bankabgleich', 'bank-abgleich', 'camt', 'kontoauszug'],
    icon: Landmark,
    category: 'Finanzen',
    actionId: 'nav-bank-abgleich',
    actionParams: { path: '/finance/bank-abgleich' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'nav-lastschriften-debitoren',
    label: 'Lastschriften Debitoren',
    keywords: ['lastschriften-debitoren', 'sepa lastschrift'],
    icon: CreditCard,
    category: 'Finanzen',
    actionId: 'nav-lastschriften-debitoren',
    actionParams: { path: '/finance/lastschriften-debitoren' },
    mcp: { intent: 'navigate', businessDomain: 'finance' },
  },
  {
    id: 'finance-booking',
    label: 'Buchung erfassen',
    keywords: ['buchung', 'fibu', 'erfassen', 'buchen'],
    icon: Calculator,
    category: 'Finanzen',
    actionId: 'finance-booking',
    actionParams: { path: '/finance/bookings/new' },
    mcp: { intent: 'create-booking', businessDomain: 'finance' },
  },

  // ── Agrar ──────────────────────────────────────────────────────────────────
  {
    id: 'nav-ernte-annahme',
    label: 'Ernte-Annahme',
    keywords: ['ernte', 'annahme', 'ernteannahme', 'harvest', 'warenannahme'],
    icon: Tractor,
    category: 'Agrar',
    actionId: 'nav-ernte-annahme',
    actionParams: { path: '/agrar/annahme' },
    mcp: { intent: 'navigate', businessDomain: 'agrar' },
  },
  {
    id: 'nav-agrar-vertraege',
    label: 'Agrar-Verträge',
    keywords: ['vertrag', 'verträge', 'agrar', 'kontrakt', 'liefervertrag'],
    icon: FileText,
    category: 'Agrar',
    actionId: 'nav-agrar-vertraege',
    actionParams: { path: '/agrar/vertraege' },
    mcp: { intent: 'navigate', businessDomain: 'agrar' },
  },
  {
    id: 'nav-silos',
    label: 'Silo-Status',
    keywords: ['silo', 'silos', 'lager', 'getreide', 'status'],
    icon: Database,
    category: 'Agrar',
    actionId: 'nav-silos',
    actionParams: { path: '/lager/silos' },
    mcp: { intent: 'navigate', businessDomain: 'agrar' },
  },
  {
    id: 'nav-schlaege',
    label: 'Schläge / Feldbuch',
    keywords: ['schlag', 'schläge', 'feldbuch', 'flurstück', 'fläche'],
    icon: Leaf,
    category: 'Agrar',
    actionId: 'nav-schlaege',
    actionParams: { path: '/agrar/schlaege' },
    mcp: { intent: 'navigate', businessDomain: 'agrar' },
  },
  {
    id: 'nav-rohware-annahme',
    label: 'Rohware-Annahme',
    keywords: ['rohware', 'annahme', 'wiegeschein', 'rohstoff'],
    icon: QrCode,
    category: 'Agrar',
    actionId: 'nav-rohware-annahme',
    actionParams: { path: '/agrar/annahme/rohware' },
    mcp: { intent: 'navigate', businessDomain: 'agrar' },
  },

  // ── POS ────────────────────────────────────────────────────────────────────
  {
    id: 'nav-pos-terminal',
    label: 'POS Terminal',
    keywords: ['pos', 'terminal', 'kasse', 'verkauf', 'kassensystem'],
    icon: Monitor,
    category: 'POS',
    actionId: 'nav-pos-terminal',
    actionParams: { path: '/pos/terminal' },
    mcp: { intent: 'navigate', businessDomain: 'pos' },
  },
  {
    id: 'nav-tagesabschluss',
    label: 'Tagesabschluss POS',
    keywords: ['tagesabschluss', 'abschluss', 'pos', 'kasse', 'abrechnung'],
    icon: CheckSquare,
    category: 'POS',
    actionId: 'nav-tagesabschluss',
    actionParams: { path: '/pos/tagesabschluss-enhanced' },
    mcp: { intent: 'navigate', businessDomain: 'pos' },
  },
  {
    id: 'nav-pos-retoure',
    label: 'Retoure',
    keywords: ['retoure', 'rückgabe', 'return', 'gutschrift', 'pos'],
    icon: RefreshCw,
    category: 'POS',
    actionId: 'nav-pos-retoure',
    actionParams: { path: '/pos/retoure' },
    mcp: { intent: 'navigate', businessDomain: 'pos' },
  },
  {
    id: 'nav-suspended-sales',
    label: 'Offene Bons',
    keywords: ['offen', 'bon', 'pausiert', 'verkäufe', 'park', 'suspended', 'pos'],
    icon: ShoppingCart,
    category: 'POS',
    actionId: 'nav-suspended-sales',
    actionParams: { path: '/pos/suspended-sales' },
    mcp: { intent: 'navigate', businessDomain: 'pos' },
  },

  // ── CRM ────────────────────────────────────────────────────────────────────
  {
    id: 'nav-crm-kunden',
    label: 'Kunden (Stammdaten)',
    keywords: ['kunden', 'crm', 'kontakte', 'customer', 'betrieb', 'stammdaten', 'verkauf'],
    icon: Users,
    category: 'CRM',
    actionId: 'nav-crm-kunden',
    actionParams: { path: '/verkauf/kunden-liste' },
    mcp: { intent: 'navigate', businessDomain: 'crm', requiredScopes: ['crm:read'] },
  },
  {
    id: 'nav-crm-leads',
    label: 'Leads',
    keywords: ['leads', 'verkaufschancen', 'opportunities', 'crm'],
    icon: Target,
    category: 'CRM',
    actionId: 'nav-crm-leads',
    actionParams: { path: '/crm/leads' },
    mcp: { intent: 'view-leads', businessDomain: 'crm', requiredScopes: ['crm:read'] },
  },
  {
    id: 'nav-crm-aktivitaeten',
    label: 'Aktivitäten',
    keywords: ['aktivitäten', 'termine', 'aufgaben', 'crm', 'activities'],
    icon: Calendar,
    category: 'CRM',
    actionId: 'nav-crm-aktivitaeten',
    actionParams: { path: '/crm/aktivitaeten' },
    mcp: { intent: 'view-activities', businessDomain: 'crm', requiredScopes: ['crm:read'] },
  },
  {
    id: 'nav-crm-betriebsprofile',
    label: 'Betriebsprofile',
    keywords: ['betriebsprofil', 'betriebe', 'landwirt', 'farm', 'crm'],
    icon: Tractor,
    category: 'CRM',
    actionId: 'nav-crm-betriebsprofile',
    actionParams: { path: '/crm/betriebsprofile' },
    mcp: { intent: 'view-farm-profiles', businessDomain: 'crm', requiredScopes: ['crm:read'] },
  },
  {
    id: 'nav-crm-kampagnen',
    label: 'Kampagnen',
    keywords: ['kampagne', 'marketing', 'newsletter', 'crm'],
    icon: Zap,
    category: 'CRM',
    actionId: 'nav-crm-kampagnen',
    actionParams: { path: '/crm/campaigns' },
    mcp: { intent: 'navigate', businessDomain: 'crm', requiredScopes: ['crm:read'] },
  },

  // ── Admin ──────────────────────────────────────────────────────────────────
  {
    id: 'nav-compliance-dashboard',
    label: 'Compliance Dashboard',
    keywords: ['compliance', 'dashboard', 'admin', 'aufsicht'],
    icon: ShieldCheck,
    category: 'Admin',
    actionId: 'nav-compliance-dashboard',
    actionParams: { path: '/admin/compliance' },
    mcp: { intent: 'navigate', businessDomain: 'admin', requiredScopes: ['admin:all'] },
  },
  {
    id: 'nav-data-quality',
    label: 'Datenqualität',
    keywords: ['datenqualität', 'qualität', 'data quality', 'admin'],
    icon: CheckSquare,
    category: 'Admin',
    actionId: 'nav-data-quality',
    actionParams: { path: '/admin/data-quality' },
    mcp: { intent: 'navigate', businessDomain: 'admin', requiredScopes: ['admin:all'] },
  },
  {
    id: 'settings',
    label: 'Systemeinstellungen',
    keywords: ['system', 'settings', 'einstellungen', 'konfiguration'],
    icon: Settings,
    category: 'Admin',
    actionId: 'settings',
    actionParams: { path: '/settings' },
    mcp: { intent: 'configure-system', businessDomain: 'admin', requiredScopes: ['admin:all'] },
  },
  {
    id: 'nav-benutzerverwaltung',
    label: 'Benutzerverwaltung',
    keywords: ['benutzer', 'user', 'rollen', 'rechte', 'admin'],
    icon: Users,
    category: 'Admin',
    actionId: 'nav-benutzerverwaltung',
    actionParams: { path: '/admin/users' },
    mcp: { intent: 'navigate', businessDomain: 'admin', requiredScopes: ['admin:all'] },
  },

  // ── Wissen ─────────────────────────────────────────────────────────────────
  {
    id: 'nav-wissensbasis',
    label: 'Wissensbasis',
    keywords: ['wissen', 'wissensbasis', 'knowledge', 'handbuch', 'hilfe'],
    icon: BookOpen,
    category: 'Wissen',
    actionId: 'nav-wissensbasis',
    actionParams: { path: '/wissen/wissensbasis' },
    mcp: { intent: 'navigate', businessDomain: 'help' },
  },

  // ── Hilfe / KI ─────────────────────────────────────────────────────────────
  {
    id: 'help-ai',
    label: 'Ask VALEO (AI-Hilfe)',
    keywords: ['help', 'hilfe', 'ai', 'ask', 'frage', 'assistent'],
    icon: HelpCircle,
    category: 'Hilfe',
    actionId: 'ai-ask-valeo',
    actionParams: { eventName: 'open-ask-valeo' },
    mcp: { intent: 'ai-assistance', businessDomain: 'help' },
  },
  {
    id: 'nav-dashboard',
    label: 'Dashboard',
    keywords: ['dashboard', 'startseite', 'home', 'übersicht'],
    icon: LayoutDashboard,
    category: 'Navigation',
    actionId: 'nav-dashboard',
    actionParams: { path: '/' },
    mcp: { intent: 'navigate', businessDomain: 'core' },
  },
]

// ── Schnellaktionen ──────────────────────────────────────────────────────────
const QUICK_ACTION_COMMANDS: PaletteCommand[] = [
  {
    id: 'action-new-sales-order',
    label: 'Neuer Verkaufsauftrag',
    keywords: ['neu', 'auftrag', 'anlegen', 'erstellen', 'sales', 'order'],
    icon: ShoppingCart,
    category: 'Aktionen',
    actionId: 'action-new-sales-order',
    actionParams: { path: '/verkauf/auftraege/neu' },
    mcp: { intent: 'create-sales-order', businessDomain: 'sales', requiredScopes: ['sales:write'] },
  },
  {
    id: 'action-new-eingangsrechnung',
    label: 'Neue Eingangsrechnung',
    keywords: ['neu', 'eingangsrechnung', 'rechnungseingang', 'kreditor'],
    icon: ReceiptText,
    category: 'Aktionen',
    actionId: 'action-new-eingangsrechnung',
    actionParams: { path: '/einkauf/rechnungseingang' },
    mcp: { intent: 'create-invoice', businessDomain: 'procurement', requiredScopes: ['procurement:write'] },
  },
  {
    id: 'action-pos-terminal-open',
    label: 'POS Terminal öffnen',
    keywords: ['pos', 'terminal', 'kasse', 'öffnen'],
    icon: Monitor,
    category: 'Aktionen',
    actionId: 'action-pos-terminal-open',
    actionParams: { path: '/pos/terminal' },
    mcp: { intent: 'quick-action', businessDomain: 'pos' },
  },
  {
    id: 'action-tagesabschluss-starten',
    label: 'Tagesabschluss starten',
    keywords: ['tagesabschluss', 'starten', 'abschluss', 'pos', 'kasse'],
    icon: CheckSquare,
    category: 'Aktionen',
    actionId: 'action-tagesabschluss-starten',
    actionParams: { path: '/pos/tagesabschluss-enhanced' },
    mcp: { intent: 'quick-action', businessDomain: 'pos' },
  },
]

const AGRAR_COMMANDS: PaletteCommand[] = [
  {
    id: 'agrar-seed-list',
    label: 'Saatgut-Liste oeffnen',
    keywords: ['agrar', 'saatgut', 'liste', 'seed'],
    icon: Sprout,
    category: 'Agrar',
    actionId: 'agrar-seed-list',
    actionParams: { path: '/agrar/saatgut' },
    mcp: {
      intent: 'open-seed-list',
      businessDomain: 'agrar',
    },
  },
  {
    id: 'agrar-seed-master',
    label: 'Saatgut Stammdaten',
    keywords: ['agrar', 'saatgut', 'stamm', 'detail'],
    icon: Sprout,
    category: 'Agrar',
    actionId: 'agrar-seed-master',
    actionParams: { path: '/agrar/saatgut/stamm?id=SEED-00123' },
    mcp: {
      intent: 'open-seed-master',
      businessDomain: 'agrar',
    },
  },
  {
    id: 'agrar-seed-order',
    label: 'Saatgut-Bestellung anlegen',
    keywords: ['agrar', 'saatgut', 'bestellung', 'wizard'],
    icon: ShoppingCart,
    category: 'Agrar',
    actionId: 'agrar-seed-order',
    actionParams: { path: '/agrar/saatgut/bestellung' },
    mcp: {
      intent: 'create-seed-order',
      businessDomain: 'agrar',
    },
  },
  {
    id: 'agrar-fertilizer-list',
    label: 'Duenger-Liste oeffnen',
    keywords: ['agrar', 'duenger', 'fertilizer', 'liste'],
    icon: Warehouse,
    category: 'Agrar',
    actionId: 'agrar-fertilizer-list',
    actionParams: { path: '/agrar/duenger' },
    mcp: {
      intent: 'open-fertilizer-list',
      businessDomain: 'agrar',
    },
  },
]

function appendUniqueCommands(target: PaletteCommand[], incoming: PaletteCommand[]): void {
  const existingIds = new Set(target.map((item) => item.id))
  for (const item of incoming) {
    if (!existingIds.has(item.id)) {
      target.push(item)
      existingIds.add(item.id)
    }
  }
}

function supportsAgrarCommand(command: { actionParams?: Record<string, unknown> }): boolean {
  const path = command.actionParams?.path
  return typeof path === 'string' ? !path.startsWith('/agrar') : true
}

function buildMaskCommands(maskRegistry: MaskRegistryEntry[] | undefined, agrarEnabled: boolean): PaletteCommand[] {
  if (!maskRegistry || maskRegistry.length === 0) {
    return []
  }

  return maskRegistry
    .filter((mask) => mask.mask_class === 'A' || mask.mask_class === 'B')
    .filter((mask) => agrarEnabled || (mask.domain !== 'agrar' && !mask.route.startsWith('/agrar')))
    .sort((left, right) => {
      if (left.mask_class !== right.mask_class) {
        return left.mask_class.localeCompare(right.mask_class)
      }
      return left.label.localeCompare(right.label, 'de')
    })
    .map((mask) => ({
      id: `mask:${mask.mask_id}`,
      label: mask.label,
      keywords: [
        mask.mask_id,
        mask.route,
        mask.domain,
        mask.mask_class,
        mask.process_key ?? '',
        mask.explainability,
        mask.requires_approval_ui ? 'approval' : '',
        mask.wave1_contract ? 'wave1' : '',
      ].filter((keyword): keyword is string => keyword.length > 0),
      icon: mask.domain === 'agrar' ? Sprout : mask.domain === 'finance' ? Calculator : FileText,
      category: mask.mask_class === 'A' ? 'Kernprozesse' : 'Prozessmasken',
      actionId: `mask:${mask.mask_id}`,
      actionParams: {
        path: mask.route,
        maskId: mask.mask_id,
        maskClass: mask.mask_class,
        processKey: mask.process_key ?? null,
      },
      hint: shortPathAlias(mask.route),
      mcp: {
        intent: 'open-process-mask',
        businessDomain: mask.domain,
      },
    }))
}

// ── Omnibox-Katalog-Anreicherung (UIX-060) ───────────────────────────────────
// Der Backend-Katalog liefert kuratierte Synonyme + reale Listen-Route je
// ScreenDefinition. Wir mergen ihn ueber die Route (== actionParams.path) in
// den bestehenden Command-Katalog: vorhandene Commands bekommen die Synonyme
// als zusaetzliche keywords; Katalog-Eintraege ohne passenden Command werden
// synthetisiert, damit auch bisher nur per Menue erreichbare Masken ueber die
// Omnibox findbar werden. Reine Funktion — im Compiler/Tests wiederverwendbar.

const OMNIBOX_DOMAIN_ICONS: Record<string, ComponentType<{ className?: string }>> = {
  agrar: Sprout,
  finance: Calculator,
  sales: ShoppingCart,
  einkauf: Truck,
  lager: Warehouse,
  crm: Users,
  futtermittel: Leaf,
  qualitaet: ShieldCheck,
}

function normalizePath(path: string): string {
  const trimmed = path.split('?')[0].replace(/\/+$/, '')
  return trimmed.toLowerCase()
}

/** Letztes nicht-parametrisches Pfadsegment — Alias statt technischer Screen-ID. */
export function shortPathAlias(path: string | undefined): string | undefined {
  if (!path) return undefined
  const segments = path.split(/[?#]/, 1)[0].replace(/^\/+|\/+$/g, '').split('/').filter(Boolean)
  return [...segments].reverse().find((segment) => !segment.startsWith(':') && !segment.startsWith('$'))
}

function withPathAlias(command: PaletteCommand): PaletteCommand {
  const path = typeof command.actionParams?.path === 'string' ? command.actionParams.path : undefined
  const alias = shortPathAlias(path)
  if (!alias) return command
  return {
    ...command,
    hint: alias,
    keywords: mergeKeywords(command.keywords, [alias]),
  }
}

function mergeKeywords(existing: string[], incoming: string[]): string[] {
  const seen = new Set(existing.map((k) => k.toLowerCase()))
  const merged = [...existing]
  for (const keyword of incoming) {
    const key = keyword.trim()
    if (key.length === 0 || seen.has(key.toLowerCase())) continue
    merged.push(key)
    seen.add(key.toLowerCase())
  }
  return merged
}

export function enrichCommandsWithOmniboxCatalog(
  commands: PaletteCommand[],
  catalog: OmniboxCatalogEntry[] | undefined,
  agrarEnabled: boolean,
): PaletteCommand[] {
  if (!catalog || catalog.length === 0) return commands

  const byPath = new Map<string, PaletteCommand>()
  for (const command of commands) {
    const path = command.actionParams?.path
    if (typeof path === 'string') byPath.set(normalizePath(path), command)
  }

  const enriched = commands.map((command) => ({ ...command }))
  const enrichedByPath = new Map<string, PaletteCommand>()
  for (const command of enriched) {
    const path = command.actionParams?.path
    if (typeof path === 'string') enrichedByPath.set(normalizePath(path), command)
  }

  const synthesized: PaletteCommand[] = []
  for (const entry of catalog) {
    if (!entry.route) continue
    if (!agrarEnabled && (entry.domain === 'agrar' || entry.route.startsWith('/agrar'))) continue

    const synonyms = [...entry.synonyms, ...entry.example_prompts]
    const target = enrichedByPath.get(normalizePath(entry.route))
    if (target) {
      target.keywords = mergeKeywords(target.keywords, synonyms)
      const alias = shortPathAlias(entry.route)
      if (alias) {
        target.hint = alias
        target.keywords = mergeKeywords(target.keywords, [alias])
      }
      continue
    }
    // Kein passender Command → synthetisieren, damit die Maske findbar wird.
    synthesized.push(withPathAlias({
      id: `omnibox:${entry.screen_id}`,
      label: entry.title,
      keywords: mergeKeywords([entry.screen_id, entry.domain], synonyms),
      icon: OMNIBOX_DOMAIN_ICONS[entry.domain] ?? FileText,
      category: 'Masken',
      actionId: `omnibox:${entry.screen_id}`,
      actionParams: { path: entry.route, screenId: entry.screen_id },
      hint: shortPathAlias(entry.route),
      mcp: { intent: 'navigate', businessDomain: entry.domain || 'core' },
    }))
  }

  appendUniqueCommands(enriched, synthesized)
  return enriched
}

export function buildPaletteCommands({
  agrarEnabled,
  navigationShortcuts,
  maskRegistry,
  userScopes,
  typedFachaktionen,
}: BuildPaletteCommandsOptions): PaletteCommand[] {
  const commands: PaletteCommand[] = [...BASE_COMMANDS]

  // Schnellaktionen immer einfügen (agrar-Aktionen nur wenn agrar aktiv)
  appendUniqueCommands(
    commands,
    agrarEnabled
      ? QUICK_ACTION_COMMANDS
      : QUICK_ACTION_COMMANDS.filter((cmd) => {
          const path = cmd.actionParams?.path
          return typeof path === 'string' ? !path.startsWith('/agrar') : true
        }),
  )

  if (agrarEnabled) {
    appendUniqueCommands(commands, AGRAR_COMMANDS)
  }

  const navigationCommands: PaletteCommand[] = navigationShortcuts
    .filter((shortcut) => (agrarEnabled ? true : !shortcut.path.startsWith('/agrar')))
    .map((shortcut) => ({
      id: `nav-${shortcut.id}`,
      label: shortcut.label,
      keywords: shortcut.keywords ?? [],
      icon: shortcut.icon,
      category: 'Navigation',
      actionId: `nav-${shortcut.id}`,
      actionParams: { path: shortcut.path },
      mcp: {
        intent: 'navigate',
        businessDomain: 'core',
      },
    }))

  const actionCommands: PaletteCommand[] = ACTION_SHORTCUTS
    .filter((shortcut) => (agrarEnabled ? true : !shortcut.path.startsWith('/agrar')))
    .map((shortcut) => ({
      id: shortcut.id,
      label: shortcut.label,
      keywords: shortcut.keywords ?? [],
      icon: shortcut.icon,
      category: 'Aktionen',
      shortcut: shortcut.shortcut,
      actionId: shortcut.id,
      actionParams: { path: shortcut.path },
      mcp: {
        intent: 'quick-action',
        businessDomain: 'core',
      },
    }))

  const aiCommands: PaletteCommand[] = AI_SHORTCUTS.map((shortcut) => ({
    id: shortcut.id,
    label: shortcut.label,
    keywords: shortcut.keywords ?? [],
    icon: shortcut.icon,
    category: 'KI',
    actionId: shortcut.id,
    actionParams:
      shortcut.type === 'navigate'
        ? { path: shortcut.path }
        : {
            eventName: shortcut.eventName,
            eventDetail: shortcut.eventPayload,
          },
    mcp: {
      intent: 'ai-action',
      businessDomain: 'ai',
    },
  }))

  const fachaktionCommands: PaletteCommand[] = authorizeFachaktionen(
    typedFachaktionen ?? WORKSPACE_FACHAKTIONEN,
    userScopes,
  )
    .filter((action) => agrarEnabled || action.businessDomain !== 'agrar')
    .map((action) => {
      const entry = mapFachaktionToCommand(action)
      return {
        ...entry,
        icon: OMNIBOX_DOMAIN_ICONS[entry.mcp.businessDomain] ?? FileText,
      }
    })

  appendUniqueCommands(commands, navigationCommands)
  appendUniqueCommands(commands, actionCommands)
  appendUniqueCommands(commands, aiCommands)
  appendUniqueCommands(commands, buildMaskCommands(maskRegistry, agrarEnabled))
  appendUniqueCommands(commands, fachaktionCommands)

  const visible = agrarEnabled ? commands : commands.filter(supportsAgrarCommand)
  return visible.map(withPathAlias)
}
