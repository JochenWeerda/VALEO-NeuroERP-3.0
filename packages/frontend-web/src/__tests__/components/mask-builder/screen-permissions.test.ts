import { describe, expect, it } from 'vitest'
import { getScreenPermissions } from '@/components/mask-builder/runtime/screen-permissions'
import type { ScreenDefinition } from '@/components/mask-builder/schema'
import type { User } from '@/lib/auth'

const user = (scopes: string[] = [], roles: string[] = []): User => ({
  sub: 'test', name: 'Test', email: 'test@example.invalid', exp: 9999999999, scopes, roles,
})
const screen: ScreenDefinition = {
  schemaVersion: 1, id: 'logistik/test', domain: 'logistics', mode: 'list', title: 'Test',
  permissions: ['logistics:write'], // A schema cannot grant itself access.
  actions: [
    { key: 'read', label: 'Read', permission: 'logistics:read' },
    { key: 'write', label: 'Write', permission: 'logistics:write' },
  ],
}
describe('authenticated mask permission projection', () => {
  it('projects declared form permissions for consent and shipping from the server roles', () => {
    const consent: ScreenDefinition = { ...screen, id: 'personal/bewerbung-einwilligung',
      actions: [{ key: 'erteilen', label: 'Erteilen', permission: 'personal.bewerbung.write' }] }
    const shipping: ScreenDefinition = { ...screen, id: 'logistik/versandprofile',
      actions: [{ key: 'profil', label: 'Profil speichern', permission: 'logistics.versandprofil.write' }] }
    expect(getScreenPermissions(consent, user([], ['PERSONAL_BEARBEITEN']))).toEqual(['personal.bewerbung.write'])
    expect(getScreenPermissions(consent, user(['personal.bewerbung.write'], ['PERSONAL_LESEN']))).toEqual([])
    expect(getScreenPermissions(shipping, user([], ['LAGER_BEARBEITEN']))).toEqual(['logistics.versandprofil.write'])
    expect(getScreenPermissions(shipping, user(['logistics.versandprofil.write'], ['LAGER_LESEN']))).toEqual([])
  })
  it('projects mail workspace write and send rights only for CRM API write roles', () => {
    const mail: ScreenDefinition = { ...screen, id: 'crm/mail-arbeitsplatz', domain: 'crm',
      actions: [{ key: 'draft', label: 'Neue Mail', permission: 'crm.mail.write' }],
      tables: [{ key: 'messages', label: 'Rollenpostfach', columns: [],
        rowActions: [{ key: 'queue', label: 'Senden', permission: 'crm.mail.send' }] }],
    }
    expect(getScreenPermissions(mail, user([], ['SALES_BEARBEITEN']))).toEqual(['crm.mail.write', 'crm.mail.send'])
    expect(getScreenPermissions(mail, user(['crm.mail.send'], ['CRM_LESEN']))).toEqual([])
    expect(getScreenPermissions(mail, user([], ['manager']))).toEqual([])
  })

  it('leaves portal actions to the server-side portal right (no token scope exists for them)', () => {
    const portal: ScreenDefinition = { ...screen, id: 'portal/erklaerungen', domain: 'portal',
      tables: [{ key: 'list', label: 'Erklaerungen', columns: [],
        rowActions: [{ key: 'pdf', label: 'Vordruck', permission: 'portal.read' },
          { key: 'abgeben', label: 'Abgeben', permission: 'portal.write' }] }],
    }
    expect(getScreenPermissions(portal, user([], []))).toEqual(['portal.read', 'portal.write'])
    expect(getScreenPermissions(portal, null)).toEqual([])
  })

  it('denies anonymous users and ignores schema grants', () => {
    expect(getScreenPermissions(screen, null)).toEqual([])
    expect(getScreenPermissions(screen, user())).toEqual([])
  })
  it('keeps read and write distinct', () => {
    expect(getScreenPermissions(screen, user(['logistics:read']))).toEqual(['logistics:read'])
    expect(getScreenPermissions(screen, user(['logistics:write']))).toEqual(['logistics:read', 'logistics:write'])
  })
  it('projects declared permissions for admin only', () => {
    expect(getScreenPermissions(screen, user(['admin:all']))).toEqual(['logistics:read', 'logistics:write'])
    expect(getScreenPermissions(screen, user([], ['admin']))).toEqual(['logistics:read', 'logistics:write'])
  })
  it('matches the canonical lead write roles including creation', () => {
    const lead: ScreenDefinition = { ...screen, id: 'crm/lead', domain: 'crm', actions: [],
      creation: { endpoint: '/api/v1/crm/leads', permission: 'crm.lead.create', detailRoute: '/crm/lead/{entity_id}' } }
    expect(getScreenPermissions(lead, user([], ['CRM_LESEN']))).toEqual([])
    expect(getScreenPermissions(lead, user([], ['CRM_BEARBEITEN']))).toEqual(['crm.lead.create'])
  })
  it('matches CRM write roles for Kontakt creation', () => {
    const kontakt: ScreenDefinition = { ...screen, id: 'crm/kontakt', domain: 'crm', actions: [],
      creation: { endpoint: '/api/v1/crm/contacts/', permission: 'crm.contact.create', detailRoute: '/crm/kontakt/{entity_id}' } }
    expect(getScreenPermissions(kontakt, user([], ['FINANCE_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(kontakt, user([], ['CRM_BEARBEITEN']))).toEqual(['crm.contact.create'])
  })
  it('matches SCHREIBEN AGRAR roles for Saatgut/Duenger creation', () => {
    const saatgut: ScreenDefinition = { ...screen, id: 'agrar/saatgut', domain: 'agrar', actions: [],
      creation: { endpoint: '/api/v1/agrar/saatgut/', permission: 'agrar.saatgut.create', detailRoute: '/agrar/saatgut/{entity_id}' } }
    expect(getScreenPermissions(saatgut, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(saatgut, user([], ['AGRAR_BEARBEITEN']))).toEqual(['agrar.saatgut.create'])
    expect(getScreenPermissions(saatgut, user([], ['HARVEST_ADMIN']))).toEqual(['agrar.saatgut.create'])
  })
  it('matches FINANCE write roles for Bankkonto/Kreditor creation', () => {
    const bank: ScreenDefinition = { ...screen, id: 'finance/bankkonto', domain: 'finance', actions: [],
      creation: { endpoint: '/api/v1/banken/konten', permission: 'finance.bankkonto.create', detailRoute: '/finance/bankkonto/{entity_id}' } }
    expect(getScreenPermissions(bank, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(bank, user([], ['FINANCE_BEARBEITEN']))).toEqual(['finance.bankkonto.create'])
  })
  it('matches CRM/SALES write roles for Opportunity creation', () => {
    const opp: ScreenDefinition = { ...screen, id: 'crm/opportunity', domain: 'crm', actions: [],
      creation: { endpoint: '/api/v1/crm/opportunities/', permission: 'crm.opportunity.create', detailRoute: '/crm/opportunity/{entity_id}' } }
    expect(getScreenPermissions(opp, user([], ['FINANCE_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(opp, user([], ['CRM_BEARBEITEN']))).toEqual(['crm.opportunity.create'])
    expect(getScreenPermissions(opp, user([], ['SALES_ADMIN']))).toEqual(['crm.opportunity.create'])
  })
  it('matches EINKAUF write roles for Anfrage creation', () => {
    const anfrage: ScreenDefinition = { ...screen, id: 'einkauf/anfrage', domain: 'einkauf', actions: [],
      creation: { endpoint: '/api/v1/einkauf/anfragen', permission: 'einkauf.anfrage.create', detailRoute: '/einkauf/anfrage/{entity_id}' } }
    expect(getScreenPermissions(anfrage, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(anfrage, user([], ['EINKAUF_BEARBEITEN']))).toEqual(['einkauf.anfrage.create'])
  })
  it('matches EINKAUF write roles for Angebot and Anlieferavis creation', () => {
    const angebot: ScreenDefinition = { ...screen, id: 'einkauf/angebot', domain: 'einkauf', actions: [],
      creation: { endpoint: '/api/v1/einkauf/angebote', permission: 'einkauf.angebot.create', detailRoute: '/einkauf/angebot/{entity_id}' } }
    const avis: ScreenDefinition = { ...screen, id: 'einkauf/anlieferavis', domain: 'einkauf', actions: [],
      creation: { endpoint: '/api/v1/einkauf/anlieferavis', permission: 'einkauf.anlieferavis.create', detailRoute: '/einkauf/anlieferavis/{entity_id}' } }
    expect(getScreenPermissions(angebot, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(angebot, user([], ['EINKAUF_BEARBEITEN']))).toEqual(['einkauf.angebot.create'])
    expect(getScreenPermissions(avis, user([], ['EINKAUF_ADMIN']))).toEqual(['einkauf.anlieferavis.create'])
  })
  it('matches QUALITAET write roles for Reklamation creation', () => {
    const rek: ScreenDefinition = { ...screen, id: 'qualitaet/reklamation', domain: 'qualitaet', actions: [],
      creation: { endpoint: '/api/v1/reklamationen', permission: 'qualitaet.reklamation.create', detailRoute: '/qualitaet/reklamation/{entity_id}', responseIdKey: 'reklamation_id' } }
    expect(getScreenPermissions(rek, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(rek, user([], ['LAGER_BEARBEITEN']))).toEqual(['qualitaet.reklamation.create'])
    expect(getScreenPermissions(rek, user([], ['AGRAR_ADMIN']))).toEqual(['qualitaet.reklamation.create'])
  })
  it('matches AGRAR write roles for Labor creation', () => {
    const labor: ScreenDefinition = { ...screen, id: 'qualitaet/labor-detail', domain: 'qualitaet', actions: [],
      creation: { endpoint: '/api/v1/qualitaet/labor-auftraege', permission: 'qualitaet.labor.create', detailRoute: '/qualitaet/labor/{entity_id}' } }
    expect(getScreenPermissions(labor, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(labor, user([], ['AGRAR_BEARBEITEN']))).toEqual(['qualitaet.labor.create'])
  })
  it('matches STAMMDATEN write roles for Artikel-Stamm creation', () => {
    const stoff: ScreenDefinition = { ...screen, id: 'stammdaten/artikel-stoffstrom', domain: 'stammdaten', actions: [],
      creation: { endpoint: '/api/v1/artikel/stoffstrom', permission: 'stammdaten.stoffstrom.create', detailRoute: '/stammdaten/artikel-stoffstrom/{entity_id}' } }
    expect(getScreenPermissions(stoff, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(stoff, user([], ['EINKAUF_BEARBEITEN']))).toEqual(['stammdaten.stoffstrom.create'])
    expect(getScreenPermissions(stoff, user([], ['LAGER_ADMIN']))).toEqual(['stammdaten.stoffstrom.create'])
  })
  it('matches CRM/SALES write roles for Verkauf-Kunde creation', () => {
    const kunde: ScreenDefinition = { ...screen, id: 'verkauf/kunde-neu', domain: 'verkauf', actions: [],
      creation: { endpoint: '/api/v1/crm/customers/', permission: 'verkauf.kunde.create', detailRoute: '/crm/customer-360/{entity_id}' } }
    expect(getScreenPermissions(kunde, user([], ['EINKAUF_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(kunde, user([], ['SALES_BEARBEITEN']))).toEqual(['verkauf.kunde.create'])
    expect(getScreenPermissions(kunde, user([], ['CRM_ADMIN']))).toEqual(['verkauf.kunde.create'])
  })
  it('matches SALES write roles for Individualpreis creation', () => {
    const preis: ScreenDefinition = { ...screen, id: 'preise/individualpreise', domain: 'preise', actions: [],
      creation: { endpoint: '/api/v1/preise/individualpreise', permission: 'preise.individualpreis.create', detailRoute: '/preise/individualpreise/{entity_id}' } }
    expect(getScreenPermissions(preis, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(preis, user([], ['SALES_BEARBEITEN']))).toEqual(['preise.individualpreis.create'])
  })
  it('matches KONTRAKT write roles for Zu-/Abschlaggruppe creation', () => {
    const zagr: ScreenDefinition = { ...screen, id: 'preise/zu-abschlaggruppen', domain: 'preise', actions: [],
      creation: { endpoint: '/api/v1/kontrakte/zuabschlagsgruppen', permission: 'preise.zuabschlaggruppe.create', detailRoute: '/preise/zu-abschlaggruppen/{entity_id}' } }
    expect(getScreenPermissions(zagr, user([], ['SALES_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(zagr, user([], ['KONTRAKT_BEARBEITEN']))).toEqual(['preise.zuabschlaggruppe.create'])
  })
  it('matches PERSONAL write roles for Schulung creation', () => {
    const schulung: ScreenDefinition = { ...screen, id: 'personal/schulung-neu', domain: 'personal', actions: [],
      creation: { endpoint: '/api/v1/training/courses', permission: 'personal.schulung.create', detailRoute: '/personal/schulungen/{entity_id}', payloadEnvelope: 'data' } }
    expect(getScreenPermissions(schulung, user([], ['CRM_BEARBEITEN']))).toEqual([])
    expect(getScreenPermissions(schulung, user([], ['PERSONAL_BEARBEITEN']))).toEqual(['personal.schulung.create'])
  })
})


describe('platform capacity remains explicit', () => {
  const administration: ScreenDefinition = { ...screen, id: 'admin/identity-budgets', domain: 'platform',
    actions: [
      { key: 'root', label: 'Mandantenbudget', permission: 'platform:quota:manage' },
      { key: 'read', label: 'Eigene Kontingente', permission: 'identity:quota:read' },
      { key: 'allocate', label: 'Vergeben', permission: 'identity:quota:allocate' },
    ] }
  it('does not project platform capacity from tenant admin or admin:all', () => {
    expect(getScreenPermissions(administration, user(['admin:all'], ['admin'])))
      .toEqual(['identity:quota:read', 'identity:quota:allocate'])
    expect(getScreenPermissions(administration, user(['platform:quota:manage'])))
      .toEqual(['platform:quota:manage', 'identity:quota:read'])
  })
  it('keeps own quota navigation available without granting allocation rights', () => {
    expect(getScreenPermissions(administration, user())).toEqual(['identity:quota:read'])
    expect(getScreenPermissions(administration, null)).toEqual([])
  })
})


describe('canonical document permission projection', () => {
  const documentScreen = (id: string): ScreenDefinition => ({ ...screen, id, domain: 'einkauf',
    actions: ['lesen', 'preise', 'bearbeiten', 'ausstellen', 'buchen', 'stornieren'].map(right => ({
      key: right, label: right, permission: `belege.${right}`,
    })) })
  it('keeps purchase and sales rights separate for the existing buyer role', () => {
    expect(getScreenPermissions(documentScreen('beleg/purchase-invoice'), user([], ['EINKAUF_BEARBEITEN'])))
      .toEqual(['belege.lesen', 'belege.preise', 'belege.bearbeiten', 'belege.ausstellen', 'belege.buchen'])
    expect(getScreenPermissions(documentScreen('beleg/sales-invoice'), user([], ['EINKAUF_BEARBEITEN'])))
      .toEqual([])
  })
  it('lets warehouse readers read without prices or mutations', () => {
    expect(getScreenPermissions(documentScreen('beleg/goods-receipt'), user(['belege:read'], ['LAGER_LESEN'])))
      .toEqual(['belege.lesen'])
  })
  it('keeps finance reversal distinct from buyer editing and manager access', () => {
    expect(getScreenPermissions(documentScreen('beleg/purchase-invoice'), user([], ['FINANCE_BEARBEITEN'])))
      .toEqual(['belege.lesen', 'belege.preise', 'belege.buchen', 'belege.stornieren'])
    expect(getScreenPermissions(documentScreen('beleg/purchase-invoice'), user([], ['manager'])))
      .not.toContain('belege.stornieren')
  })
  it('does not grant document actions from transport scopes or schema declarations', () => {
    expect(getScreenPermissions(documentScreen('beleg/purchase-invoice'), user(['belege:write', 'admin:all'])))
      .toEqual([])
    expect(getScreenPermissions(documentScreen('beleg/unknown'), user([], ['admin']))).toEqual([])
  })
})


describe('controller supervises document exceptions without posting rights', () => {
  const controlledScreen: ScreenDefinition = { ...screen, id: 'beleg/purchase-invoice', domain: 'einkauf',
    actions: ['lesen', 'preise', 'bearbeiten', 'ausstellen', 'buchen', 'stornieren', 'freigeben', 'freigeben_erhoeht']
      .map(right => ({ key: right, label: right, permission: `belege.${right}` })) }
  it.each(['controller', 'CONTROLLING'])('projects approval only for %s', role => {
    expect(getScreenPermissions(controlledScreen, user([], [role])))
      .toEqual(['belege.freigeben', 'belege.freigeben_erhoeht'])
    expect(getScreenPermissions(controlledScreen, user(['belege:write', 'admin:all'], [role])))
      .toEqual(['belege.freigeben', 'belege.freigeben_erhoeht'])
  })
  it.each(['controller', 'CONTROLLING'])('combines %s with finance reading without granting posting', role => {
    expect(getScreenPermissions(controlledScreen, user([], [role, 'FINANCE_LESEN'])))
      .toEqual(['belege.lesen', 'belege.preise', 'belege.freigeben', 'belege.freigeben_erhoeht'])
  })
})


describe('action permissions follow the command route roles', () => {
  const lead: ScreenDefinition = { ...screen, id: 'crm/lead', domain: 'crm',
    actions: [{ key: 'bearbeiten', label: 'Bearbeiten', permission: 'crm.lead.update' }] }
  const contract: ScreenDefinition = { ...screen, id: 'agrar/kontrakte', domain: 'agrar',
    actions: [{ key: 'bearbeiten', label: 'Bearbeiten', permission: 'kontrakt.update' }] }
  it('grants the edit action to the area role without a scope attribute', () => {
    expect(getScreenPermissions(lead, user([], ['CRM_BEARBEITEN']))).toEqual(['crm.lead.update'])
    expect(getScreenPermissions(lead, user([], ['CRM_LESEN']))).toEqual([])
  })
  it('a scope attribute cannot outvote the server roles', () => {
    expect(getScreenPermissions(lead, user(['crm.lead.update'], ['SALES_BEARBEITEN']))).toEqual([])
    // Kontraktaenderung verlangt die Kontraktrolle selbst; admin allein reicht dort auch serverseitig nicht.
    expect(getScreenPermissions(contract, user(['admin:all'], ['admin']))).toEqual([])
    expect(getScreenPermissions(contract, user([], ['KONTRAKT_BEARBEITEN']))).toEqual(['kontrakt.update'])
  })
})

it('requires the backend admin role for renaming a branch', () => {
  const branch = {
    id: 'admin/branches/detail',
    actions: [{ key: 'bearbeiten', label: 'Umbenennen', permission: 'admin:all' }],
  } as ScreenDefinition
  expect(getScreenPermissions(branch, user(['admin:all']))).toEqual([])
  expect(getScreenPermissions(branch, user([], ['admin']))).toEqual(['admin:all'])
})


describe('studio workbench permission prefixes (M2 open routes)', () => {
  const action = (permission: string): ScreenDefinition => ({
    ...screen,
    id: `wb/${permission}`,
    actions: [{ key: 'act', label: 'Act', permission }],
  })

  it('grants rohwarengruppe via LAGER and vermehrung via AGRAR/KONTRAKT', () => {
    expect(getScreenPermissions(action('agrar.rohwarengruppe.create'), user([], ['LAGER_BEARBEITEN']))).toEqual([
      'agrar.rohwarengruppe.create',
    ])
    expect(getScreenPermissions(action('agrar.vermehrungsvertrag.create'), user([], ['KONTRAKT_ADMIN']))).toEqual([
      'agrar.vermehrungsvertrag.create',
    ])
  })

  it('grants Mengenzeitraum/ZuAbschlag via KONTRAKT and Zins via FINANCE', () => {
    expect(getScreenPermissions(action('kontrakte.mengenzeitraum.create'), user([], ['KONTRAKT_BEARBEITEN']))).toEqual([
      'kontrakte.mengenzeitraum.create',
    ])
    expect(getScreenPermissions(action('finance.zinsabrechnung.create'), user([], ['FINANCE_ADMIN']))).toEqual([
      'finance.zinsabrechnung.create',
    ])
  })

  it('grants Admin-Ops AI/Command/Suite only to ADMIN/manager (+ Finance for AI)', () => {
    expect(getScreenPermissions(action('admin.ai_approvals.decide'), user([], ['FINANCE_BEARBEITEN']))).toEqual([
      'admin.ai_approvals.decide',
    ])
    expect(getScreenPermissions(action('admin.command_monitor.read'), user([], ['ADMIN']))).toEqual([
      'admin.command_monitor.read',
    ])
    expect(getScreenPermissions(action('admin.admin_suite.read'), user([], ['manager']))).toEqual([
      'admin.admin_suite.read',
    ])
    expect(getScreenPermissions(action('admin.command_monitor.read'), user([], ['CRM_BEARBEITEN']))).toEqual([])
  })

  it('grants Agrar-Arbeitsplaetze und Materialfluss den Fachrollen', () => {
    expect(getScreenPermissions(action('agrar.schlagkartei.read'), user([], ['AGRAR_LESEN']))).toEqual([
      'agrar.schlagkartei.read',
    ])
    expect(getScreenPermissions(action('agrar.settlement.write'), user([], ['CRM_ADMIN']))).toEqual([
      'agrar.settlement.write',
    ])
    expect(getScreenPermissions(action('lager.materialfluss.write'), user([], ['LAGER_LESEN']))).toEqual([
      'lager.materialfluss.write',
    ])
  })

  it('grants Service-Anfrage fachlich und Personal/Mitarbeiter', () => {
    expect(getScreenPermissions(action('service.anfrage.create'), user([], ['LAGER_ADMIN']))).toEqual([
      'service.anfrage.create',
    ])
    expect(getScreenPermissions(action('personal.mitarbeiter.create'), user([], ['PERSONAL_ADMIN']))).toEqual([
      'personal.mitarbeiter.create',
    ])
  })

  it('grants CRM/Opportunity/Einkauf/Qualitaet Fallback-Rollen ohne Screen-Projektion', () => {
    expect(getScreenPermissions(action('crm.contact.create'), user([], ['CRM_ADMIN']))).toEqual(['crm.contact.create'])
    expect(getScreenPermissions(action('crm.betriebsprofil.create'), user([], ['manager']))).toEqual(['crm.betriebsprofil.create'])
    expect(getScreenPermissions(action('crm.opportunity.create'), user([], ['SALES_BEARBEITEN']))).toEqual(['crm.opportunity.create'])
    expect(getScreenPermissions(action('einkauf.supplier.create'), user([], ['EINKAUF_ADMIN']))).toEqual(['einkauf.supplier.create'])
    expect(getScreenPermissions(action('qualitaet.reklamation.create'), user([], ['SALES_ADMIN']))).toEqual(['qualitaet.reklamation.create'])
    expect(getScreenPermissions(action('qualitaet.labor.create'), user([], ['HARVEST_BEARBEITEN']))).toEqual(['qualitaet.labor.create'])
  })

  it('grants Stammdaten/Verkauf/Preise/Produktion/FiBu/Lager-PIV Fallback-Rollen', () => {
    expect(getScreenPermissions(action('stammdaten.betriebsstaette.create'), user([], ['SALES_BEARBEITEN']))).toEqual([
      'stammdaten.betriebsstaette.create',
    ])
    expect(getScreenPermissions(action('verkauf.kunde.create'), user([], ['CRM_BEARBEITEN']))).toEqual(['verkauf.kunde.create'])
    expect(getScreenPermissions(action('preise.individualpreis.create'), user([], ['SALES_ADMIN']))).toEqual([
      'preise.individualpreis.create',
    ])
    expect(getScreenPermissions(action('preise.zuabschlaggruppe.create'), user([], ['KONTRAKT_BEARBEITEN']))).toEqual([
      'preise.zuabschlaggruppe.create',
    ])
    expect(getScreenPermissions(action('produktion.rezepturgruppe.create'), user([], ['FUTTERMITTEL_ADMIN']))).toEqual([
      'produktion.rezepturgruppe.create',
    ])
    expect(getScreenPermissions(action('fibu.geschaeftsjahr.create'), user([], ['FINANCE_ADMIN']))).toEqual([
      'fibu.geschaeftsjahr.create',
    ])
    expect(getScreenPermissions(action('fibu.zahlungsmeldung.create'), user([], ['FINANCE_BEARBEITEN']))).toEqual([
      'fibu.zahlungsmeldung.create',
    ])
    expect(getScreenPermissions(action('lager.massebilanz.create'), user([], ['HARVEST_ADMIN']))).toEqual([
      'lager.massebilanz.create',
    ])
    expect(getScreenPermissions(action('lager.piv.create'), user([], ['LAGER_BEARBEITEN']))).toEqual(['lager.piv.create'])
    expect(getScreenPermissions(action('agribusiness.field_service.create'), user([], ['AGRAR_BEARBEITEN']))).toEqual([
      'agribusiness.field_service.create',
    ])
  })

  it('deckt Manager-/Admin-Alternativrollen und fehlende scopes/roles ab', () => {
    const bare = { sub: 'x', name: 'X', email: 'x@example.invalid', exp: 9 } as User
    expect(getScreenPermissions(screen, bare)).toEqual([])

    const mgr = user([], ['manager'])
    expect(getScreenPermissions(action('agrar.rohwarengruppe.create'), mgr)).toEqual(['agrar.rohwarengruppe.create'])
    expect(getScreenPermissions(action('kontrakte.mengenzeitraum.create'), mgr)).toEqual(['kontrakte.mengenzeitraum.create'])
    expect(getScreenPermissions(action('finance.zinsabrechnung.create'), mgr)).toEqual(['finance.zinsabrechnung.create'])
    expect(getScreenPermissions(action('admin.ai_approvals.read'), mgr)).toEqual(['admin.ai_approvals.read'])
    expect(getScreenPermissions(action('admin.command_monitor.read'), mgr)).toEqual(['admin.command_monitor.read'])
    expect(getScreenPermissions(action('admin.admin_suite.read'), mgr)).toEqual(['admin.admin_suite.read'])
    expect(getScreenPermissions(action('lager.materialfluss.read'), mgr)).toEqual(['lager.materialfluss.read'])
    expect(getScreenPermissions(action('agrar.schlagkartei.read'), mgr)).toEqual(['agrar.schlagkartei.read'])
    expect(getScreenPermissions(action('personal.mitarbeiter.create'), mgr)).toEqual(['personal.mitarbeiter.create'])
    expect(getScreenPermissions(action('service.anfrage.create'), mgr)).toEqual(['service.anfrage.create'])

    expect(getScreenPermissions(action('agrar.rohwarengruppe.create'), user([], ['LAGER_ADMIN']))).toEqual([
      'agrar.rohwarengruppe.create',
    ])
    expect(getScreenPermissions(action('kontrakte.zuabschlag.create'), user([], ['KONTRAKT_ADMIN']))).toEqual([
      'kontrakte.zuabschlag.create',
    ])
    expect(getScreenPermissions(action('finance.kreditor.create'), user([], ['FINANCE_ADMIN']))).toEqual([
      'finance.kreditor.create',
    ])
    expect(getScreenPermissions(action('lager.materialfluss.read'), user([], ['LAGER_LESEN']))).toEqual([
      'lager.materialfluss.read',
    ])
    expect(getScreenPermissions(action('agrar.settlement.read'), user([], ['AGRAR_LESEN']))).toEqual([
      'agrar.settlement.read',
    ])
  })
})
