/**
 * Kundenakte (CRM 360) gegen den echten Stack: Liste, Neuanlage, Register, Bearbeiten, Aktivitaet.
 *
 * Kanonisch ist die native Akte `/crm/kunden/{id}` (ScreenDefinition `crm/customer-360`). Das fruehere Cockpit mit
 * Schnellaktionen (Drucken, Telefon/TAPI, KI-Zusammenfassung, Belegmenue, Uebergabe in die Belegkette) ist bei der
 * Studio-Umstellung entfallen. Diese Vertraege bleiben als `test.fixme` mit der Luecke M4-CRM-KUNDENAKTE-PARITAET
 * stehen und werden scharf, sobald die Akte die Aktion wieder anbietet.
 */
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'
import { apiToken, E2E_MANDANT } from '../../helpers/anmeldung'
import { InteractionGuard } from '../../helpers/interactionGuard'

const LUECKE = 'M4-CRM-KUNDENAKTE-PARITAET'

interface Kunde {
  id: string
  customer_number: string
  company_name: string
  city?: string | null
}

function kopf(): Record<string, string> {
  return { Authorization: `Bearer ${apiToken()}`, 'X-Tenant-ID': E2E_MANDANT }
}

// Nur Buchstaben: der InteractionGuard wertet Ziffernfolgen wie "404" im Seitentext als Fehlerseite.
function laufKennung(): string {
  return Array.from({ length: 8 }, () => String.fromCharCode(65 + Math.floor(Math.random() * 26))).join('')
}

async function legeKundeAn(request: APIRequestContext, lauf: string): Promise<Kunde> {
  const antwort = await request.post('/api/v1/crm/customers/', {
    headers: kopf(),
    data: { customer_number: `E2E-${lauf}`, company_name: `E2E Musterhof ${lauf}` },
  })
  expect(antwort.status(), await antwort.text()).toBe(201)
  return antwort.json()
}

async function leseKunde(request: APIRequestContext, id: string): Promise<Kunde> {
  const antwort = await request.get(`/api/v1/crm/customers/${id}`, { headers: kopf() })
  expect(antwort.status(), await antwort.text()).toBe(200)
  return antwort.json()
}

async function oeffneAkte(page: Page, kunde: Kunde): Promise<void> {
  await page.goto(`/crm/kunden/${kunde.id}`)
  await expect(page.getByText(kunde.company_name).first()).toBeVisible()
  await expect(page.getByTestId('action-bearbeiten')).toBeVisible()
}

test.describe('Kundenakte @full', () => {
  test('Neuer Kunde aus der Kundenliste fuehrt nach dem Speichern in die Akte', async ({ page, request }) => {
    const lauf = laufKennung()
    await page.goto('/crm')
    await page.getByRole('button', { name: 'Neuer Kunde' }).click()
    await expect(page).toHaveURL(/\/crm\/kunden\/neu$/)

    await page.getByLabel('Kunden-Nr.', { exact: true }).fill(`E2E-${lauf}`)
    await page.getByLabel('Firma', { exact: true }).fill(`E2E Neukunde ${lauf}`)
    await page.getByRole('button', { name: 'Speichern' }).click()

    await expect(page).toHaveURL(/\/crm\/kunden\/(?!neu$)[^/?#]+$/)
    await expect(page.getByText(`E2E Neukunde ${lauf}`).first()).toBeVisible()
    const id = new URL(page.url()).pathname.split('/').pop() ?? ''
    const gespeichert = await leseKunde(request, decodeURIComponent(id))
    expect(gespeichert.customer_number).toBe(`E2E-${lauf}`)
    expect(gespeichert.company_name).toBe(`E2E Neukunde ${lauf}`)

    await page.goto('/crm/kunden-liste')
    await page.getByRole('row').filter({ hasText: `E2E-${lauf}` }).click()
    await page.getByRole('button', { name: 'In Vollansicht öffnen' }).click()
    await expect(page).toHaveURL(new RegExp(`/crm/kunden/${encodeURIComponent(gespeichert.id)}$`))
    await expect(page.getByTestId('action-bearbeiten')).toBeVisible()
  })

  test('Abschnitte der Akte laden ohne Fehler', async ({ page, request }) => {
    const kunde = await legeKundeAn(request, laufKennung())
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()

    await expect(page.getByRole('region', { name: 'Stammdaten', exact: true }).getByLabel('Kundennummer'))
      .toHaveValue(kunde.customer_number)
    const abschnitte: Array<[string, string]> = [
      ['Ansprechpartner', 'table-contacts'],
      ['Finanzen', 'table-finance'],
      ['Belege', 'table-auftraege'],
      ['Aktivitaeten', 'table-aktivitaeten'],
      ['Aufgaben', 'table-aufgaben'],
      ['Kontrakte', 'table-kontrakte'],
      ['Praesente', 'table-praesente'],
      ['Chef-Anweisung', 'table-chefanweisungen'],
    ]
    const navigation = page.getByRole('navigation', { name: 'Abschnitte' })
    const links = navigation.getByRole('link')
    await expect(links.first()).toBeVisible()
    await expect.poll(() => links.evaluateAll(items =>
      new Set(items.map(item => Math.round(item.getBoundingClientRect().top))).size,
    )).toBe(1)
    for (const [name, tabelle] of abschnitte) {
      const link = navigation.getByRole('link', { name, exact: true })
      await link.click()
      const abschnitt = page.getByRole('region', { name, exact: true })
      await expect(abschnitt).toBeInViewport()
      await expect(abschnitt.getByTestId(tabelle)).toBeVisible()
      await expect(link).toBeInViewport({ ratio: 0.95 })
    }
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Bearbeiten speichert den Ort ueber den Aktionsweg', async ({ page, request }) => {
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    await oeffneAkte(page, kunde)

    await page.getByTestId('action-bearbeiten').click()
    const dialog = page.getByRole('dialog', { name: 'Bearbeiten' })
    await expect(dialog).toBeVisible()
    await expect(dialog.getByLabel('Firma', { exact: true })).toHaveValue(kunde.company_name)
    await dialog.getByLabel('Ort', { exact: true }).fill(`Aurich ${lauf}`)
    await dialog.getByRole('button', { name: 'Weiter' }).click()

    await expect(page.getByText('Bearbeiten erfolgreich').first()).toBeVisible()
    await expect(dialog).toBeHidden()
    expect((await leseKunde(request, kunde.id)).city).toBe(`Aurich ${lauf}`)
  })

  test('Aktivitaet anlegen erscheint im Abschnitt Aktivitaeten', async ({ page, request }) => {
    test.fixme(true, 'CRM-ACTIVITY-CANONICAL-20261029 (Codex): die Maske sendet den Datensatzkontext mit, '
      + 'POST /crm/customers/{id}/actions/create_activity weist jedes Feld ausser den fuenf Eingaben mit 422 ab')
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    await oeffneAkte(page, kunde)

    await page.getByTestId('action-create_activity').click()
    const dialog = page.getByRole('dialog', { name: 'Aktivitaet anlegen' })
    await dialog.getByLabel('Betreff', { exact: true }).fill(`Erntegespraech ${lauf}`)
    await dialog.getByLabel('Typ', { exact: true }).selectOption('Anruf')
    await dialog.getByLabel('Notiz', { exact: true }).fill('Lieferfenster und Menge abgestimmt.')
    await dialog.getByRole('button', { name: 'Weiter' }).click()

    await expect(page.getByText('Aktivitaet anlegen erfolgreich').first()).toBeVisible()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'Aktivitaeten', exact: true }).click()
    await expect(page.getByTestId('table-aktivitaeten')).toContainText(`Erntegespraech ${lauf}`)
  })

  test('Aktivitaet ohne Betreff wird nicht abgeschickt', async ({ page, request }) => {
    const kunde = await legeKundeAn(request, laufKennung())
    await oeffneAkte(page, kunde)
    const anlagen: string[] = []
    page.on('request', (anfrage) => {
      if (anfrage.method() === 'POST' && anfrage.url().includes('/actions/create_activity')) anlagen.push(anfrage.url())
    })

    await page.getByTestId('action-create_activity').click()
    const dialog = page.getByRole('dialog', { name: 'Aktivitaet anlegen' })
    await dialog.getByLabel('Typ', { exact: true }).selectOption('Besuch')
    await dialog.getByRole('button', { name: 'Weiter' }).click()

    await expect(dialog.getByRole('alert').first()).toBeVisible()
    await expect(dialog).toBeVisible()
    expect(anlagen).toEqual([])
  })

  test('Kundenakte drucken', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: "Drucken" laedt das Kundenstammblatt als PDF vom Server (ohne Bankverbindung).
    const kunde = await legeKundeAn(request, laufKennung())
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    const [download] = await Promise.all([page.waitForEvent('download'), page.getByTestId('action-drucken').click()])
    expect(download.suggestedFilename()).toBe(`Kundenstammblatt_${kunde.customer_number}.pdf`)
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Telefonat mit Ansprechpartner waehlen und protokollieren', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: "Anrufen" waehlt eine hinterlegte Nummer ueber tel: (TAPI/Softphone des
    // Arbeitsplatzes) und protokolliert den Anruf als Aktivitaet in der Akte.
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    const anlage = await request.post(`/api/v1/crm/customers/${kunde.id}/actions/ansprechpartner_anlegen`, {
      headers: kopf(),
      data: { first_name: 'Erika', last_name: `Muster${lauf}`, phone_1: '0491 4711' },
    })
    expect(anlage.status(), await anlage.text()).toBe(200)
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByTestId('action-anrufen').click()
    const dialog = page.getByRole('dialog', { name: 'Anrufen' })
    await dialog.getByLabel('Notiz', { exact: true }).fill('Liefertermin Saatgut abgestimmt.')
    const [antwort] = await Promise.all([
      page.waitForResponse(r => r.url().includes('/actions/anrufen') && r.request().method() === 'POST'),
      dialog.getByRole('button', { name: 'Weiter' }).click(),
    ])
    expect((await antwort.json()).waehlUri).toBe('tel:04914711')
    await expect(page.getByText('Anrufen erfolgreich').first()).toBeVisible()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'Aktivitaeten', exact: true }).click()
    await expect(page.getByTestId('table-aktivitaeten')).toContainText(`Anruf an Erika Muster${lauf}`)
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Ansprechpartner im Detail oeffnen', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: Zeilenklick oeffnet das Detailband mit allen Angaben des Ansprechpartners.
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    const anlage = await request.post(`/api/v1/crm/customers/${kunde.id}/actions/ansprechpartner_anlegen`, {
      headers: kopf(),
      data: { salutation: 'Frau', first_name: 'Erika', last_name: `Muster${lauf}`, position: 'Einkauf',
              department: 'Agrarhandel', mobile: '0170 000000', email: 'erika@example.invalid' },
    })
    expect(anlage.status(), await anlage.text()).toBe(200)
    expect((await anlage.json()).success, await anlage.text()).toBe(true)
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'Ansprechpartner', exact: true }).click()
    await page.getByRole('region', { name: 'Ansprechpartner', exact: true }).getByText(`Muster${lauf}`).click()
    const band = page.getByTestId('row-detail-band-contacts')
    await expect(band).toBeVisible()
    for (const wert of ['Frau', 'Erika', 'Agrarhandel', '0170 000000']) await expect(band).toContainText(wert)
    await page.keyboard.press('Escape')
    await guard.expectNoNewErrors(checkpoint)
  })

  test('KI-Zusammenfassung zum Kunden', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: Register "KI-Zusammenfassung" - regelbasierte Bewertung, Text optional vom Modell.
    const kunde = await legeKundeAn(request, laufKennung())
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'KI-Zusammenfassung', exact: true }).click()
    const register = page.getByRole('region', { name: 'KI-Zusammenfassung', exact: true })
    // Neuer Kunde ohne Auftrag: die Regel schlaegt das Erstgeschaeft vor und nennt ihre Quelle.
    await expect(register.getByText(/Score \d+ von 100/)).toBeVisible()
    await expect(register.getByText(/Erstgeschaeft/)).toBeVisible()
    await expect(register.getByText(/^(regelbasiert|KI)$/)).toBeVisible()
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Angebot aus der Akte mit Kundenkontext anlegen', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: Aktion "Angebot anlegen" springt in die Angebotsanlage, der Kunde ist gesetzt.
    const kunde = await legeKundeAn(request, laufKennung())
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByTestId('action-angebot_anlegen').click()
    await expect(page).toHaveURL(new RegExp(`/belege/sales_offer/neu\\?uebernahme=customer_id&uebernahmeId=${kunde.id}&`))
    // Das Kundenfeld zeigt den Kunden der Akte; gespeichert wird erst in der Belegmaske, der Server prueft den Bezug.
    await expect(page.getByText(kunde.company_name).first()).toBeVisible()
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Beleg aus dem Register Belege oeffnen', async ({ page, request }) => {
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    const definition = await request.get('/api/v1/masks/beleg/sales-order/screen-definition', { headers: kopf() })
    expect(definition.status(), await definition.text()).toBe(200)
    const auftrag = await request.post('/api/v1/docflow/', {
      headers: kopf(),
      data: {
        doc_type: 'sales_order', doc_number: `E2E-AK-${lauf}`, status: 'draft', idempotency_key: `akte-${lauf}`,
        customer_id: kunde.id, currency: 'EUR', screen_context: (await definition.json()).creationContext,
        items: [{ article_number: `E2E-${lauf}`, quantity: 1, unit: 'Stk', unit_price: 10, tax_rate: 0 }],
      },
    })
    expect(auftrag.status(), await auftrag.text()).toBe(200)
    const { id } = await auftrag.json()
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'Belege', exact: true }).click()
    await page.getByRole('region', { name: 'Belege', exact: true }).getByText(`E2E-AK-${lauf}`).click()
    await expect(page).toHaveURL(new RegExp(`/belege/sales_order/${id}$`))
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Offene Posten des Kunden in der OP-Verwaltung oeffnen', async ({ page, request }) => {
    // Teilschliessung 23.12.2026: Aktion "Offene Posten" springt mit Kundenfilter in finance/op-debitoren.
    const kunde = await legeKundeAn(request, laufKennung())
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByTestId('action-offene_posten').click()
    await expect(page).toHaveURL(new RegExp(`/finance/op-debitoren\\?kunde=${kunde.id}&kunde_name=`))
    const chip = page.getByTestId('filter-chips').locator('[data-filter-key="kunde_id"]')
    await expect(chip).toContainText('Kunde:')
    await expect(chip).toContainText(kunde.company_name)
    // Neuer Kunde ohne Rechnung: keine Zeile eines anderen Debitors darf durchrutschen.
    await expect(page.getByRole('row').filter({ hasText: /RE-|VR-/ })).toHaveCount(0)
    await chip.getByRole('button', { name: /Filter Kunde entfernen/ }).click()
    await expect(page.getByTestId('filter-chips')).toHaveCount(0)
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Belegkette Auftrag, Lieferschein, Rechnung aus der Akte', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: Einstieg "Auftrag anlegen" mit Kundenkontext; Lieferschein und Rechnung folgen
    // als Folgebelege des Auftrags und sind in Verkauf VK-01..VK-05 abgedeckt.
    const kunde = await legeKundeAn(request, laufKennung())
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByTestId('action-auftrag_anlegen').click()
    await expect(page).toHaveURL(new RegExp(`/belege/sales_order/neu\\?uebernahme=customer_id&uebernahmeId=${kunde.id}&`))
    await expect(page.getByText(kunde.company_name).first()).toBeVisible()
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Leads und Geodaten des Kunden', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: Register "Leads und Standort" - als Opportunity dieses Kunden qualifizierte Leads
    // und die Geodaten (Anschrift, Koordinaten aus kunden_geo). Eine gezeichnete Karte gibt es noch nicht.
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    const lead = await request.post('/api/v1/crm/leads/', {
      headers: kopf(), data: { company_name: `Lead Hof ${lauf}`, source: 'Messe', estimated_value: 12500 },
    })
    expect(lead.status(), await lead.text()).toBe(201)
    const qualifiziert = await request.post(`/api/v1/crm/leads/${(await lead.json()).id}/actions/qualifizieren`, {
      headers: kopf(), data: { customer_id: kunde.id },
    })
    expect((await qualifiziert.json()).success, await qualifiziert.text()).toBe(true)
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'Leads und Standort', exact: true }).click()
    await expect(page.getByRole('region', { name: 'Leads', exact: true })).toContainText(`Lead Hof ${lauf}`)
    await expect(page.getByRole('region', { name: 'Standort', exact: true })).toContainText('nicht geokodiert')
    await guard.expectNoNewErrors(checkpoint)
  })

  test('Unterlagen ablegen, ansehen und entfernen', async ({ page, request }) => {
    // Teilschliessung 24.12.2026: Register "Unterlagen" - PDF unveraendert abgelegt, Entfernen blendet nur aus.
    const lauf = laufKennung()
    const kunde = await legeKundeAn(request, lauf)
    const pdf = Buffer.from(`%PDF-1.4\n% Pachtvertrag ${lauf}\n%%EOF\n`).toString('base64')
    const ablage = await request.post(`/api/v1/crm/customers/${kunde.id}/unterlagen`, {
      headers: kopf(), data: { art: 'vertrag', bezeichnung: `Pachtvertrag ${lauf}`, inhalt: pdf },
    })
    expect(ablage.status(), await ablage.text()).toBe(201)
    const guard = new InteractionGuard(page)
    await oeffneAkte(page, kunde)
    const checkpoint = guard.checkpoint()
    await page.getByRole('navigation', { name: 'Abschnitte' }).getByRole('link', { name: 'Unterlagen', exact: true }).click()
    const register = page.getByRole('region', { name: 'Unterlagen', exact: true })
    const zeile = register.getByRole('row').filter({ hasText: `Pachtvertrag ${lauf}` })
    await expect(zeile).toBeVisible()
    const [download] = await Promise.all([page.waitForEvent('download'),
      zeile.getByRole('button', { name: 'Ansehen' }).click()])
    expect(download.suggestedFilename()).toBe(`Pachtvertrag ${lauf}.pdf`)
    await zeile.getByRole('button', { name: 'Entfernen' }).click()
    await page.getByRole('dialog').getByLabel(/Grund/).fill('Testlauf')
    await page.getByRole('dialog').getByRole('button', { name: 'Weiter' }).click()
    await page.getByRole('alertdialog').getByRole('button').last().click()
    await expect(register.getByText(`Pachtvertrag ${lauf}`)).toHaveCount(0)
    await guard.expectNoNewErrors(checkpoint)
  })
})
