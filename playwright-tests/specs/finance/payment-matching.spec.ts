/**
 * Bankabgleich und Zahlungszuordnung (FIBU-BNK-02, FIBU-AR-03) gegen den echten Stack.
 *
 * Die Workbench `finance/bank-abgleich` prüft Import, Vorschlagsdialog, Kennzahlen und Saldenvergleich.
 * Die bestätigte Zuordnung gleicht eine gebuchte Forderung über den echten Zahlungsdienst aus.
 */
import { expect, test, type APIRequestContext } from '@playwright/test'
import { apiToken, E2E_MANDANT } from '../../helpers/anmeldung'

function kopf(): Record<string, string> {
  return { Authorization: `Bearer ${apiToken()}`, 'X-Tenant-ID': E2E_MANDANT }
}

// Der Kontoauszugsimport verlangt ein Bankkonto mit gueltiger IBAN (409 sonst); je Lauf eine eigene.
function deutscheIban(lauf: string): string {
  const bban = `37040044${lauf.slice(-10).padStart(10, '0')}`
  const pruefziffer = 98n - (BigInt(`${bban}131400`) % 97n)
  return `DE${pruefziffer.toString().padStart(2, '0')}${bban}`
}

async function legeBankkontoAn(request: APIRequestContext, lauf: string): Promise<{ id: string; account_number: string }> {
  const antwort = await request.post('/api/v1/finance/bank-accounts', {
    headers: kopf(),
    data: {
      account_number: `E2E-${lauf}`,
      bank_name: 'E2E Raiffeisenbank',
      iban: deutscheIban(lauf),
      currency: 'EUR',
    },
  })
  expect(antwort.status(), await antwort.text()).toBe(201)
  return antwort.json()
}

function kontoauszugCsv(lauf: string): Buffer {
  return Buffer.from(
    [
      'date,amount,reference,remittance_info,debtor_name',
      `2026-11-02,1190.00,E2E-${lauf}-1,RE-${lauf}-1 Saatgut,Musterhof Nord GmbH`,
      `2026-11-03,-250.50,E2E-${lauf}-2,Lieferant Duenger,Agrarhandel Sued`,
    ].join('\n'),
    'utf-8',
  )
}

test.describe('Bankabgleich @full', () => {
  test('Kontoauszug importieren, Vorschläge und Kennzahlen anzeigen und Salden vergleichen', async ({ page, request }) => {
    const lauf = `${Date.now()}`
    const konto = await legeBankkontoAn(request, lauf)

    await page.goto('/finance/bank-abgleich')
    const arbeitsbereich = page.getByRole('region', { name: 'Bankabgleich Arbeitsbereich' })
    await expect(arbeitsbereich).toBeVisible()

    await arbeitsbereich.getByLabel('Bankkonto').selectOption(konto.id)
    await arbeitsbereich.getByLabel('Kontoauszug').setInputFiles({
      name: `kontoauszug-${lauf}.csv`,
      mimeType: 'text/csv',
      buffer: kontoauszugCsv(lauf),
    })
    await page.getByRole('button', { name: 'Kontoauszug importieren' }).click()

    await expect(page.getByText('2 Zeilen importiert')).toBeVisible()
    const zeilen = arbeitsbereich.locator('tbody tr')
    await expect(zeilen).toHaveCount(2)
    await expect(zeilen.filter({ hasText: `E2E-${lauf}-1` })).toContainText('1190.00 EUR')
    await expect(zeilen.filter({ hasText: `E2E-${lauf}-2` })).toContainText('-250.50 EUR')
    await expect(arbeitsbereich.getByText('Umsatzsumme: 939.50 EUR')).toBeVisible()
    await expect(arbeitsbereich.getByText('Offene Zuordnungen: 2')).toBeVisible()
    await expect(arbeitsbereich.getByText(/Auto-Match-Rate: 0/)).toBeVisible()

    await zeilen.filter({ hasText: `E2E-${lauf}-1` }).getByRole('button', { name: 'Zuordnen' }).click()
    const vorschlaege = page.getByRole('dialog', { name: 'Umsatz zuordnen' })
    await expect(vorschlaege.getByText('Vorschläge für offene Posten')).toBeVisible()
    await vorschlaege.getByRole('button', { name: 'Schließen', exact: true }).click()

    // Eine CSV-Datei traegt keinen Bank-Saldonachweis, das neue Konto keine Hauptbuchzuordnung: der Abgleich muss
    // das als unvollstaendig melden statt "Salden stimmen ueberein".
    await page.getByRole('button', { name: 'Salden vergleichen' }).click()
    await expect(page.getByText('CSV-Dateien enthalten keinen Bank-Saldonachweis.')).toBeVisible()
    await expect(arbeitsbereich.getByText('Salden stimmen überein')).toHaveCount(0)
    await expect(page.getByText('Abgleich fehlgeschlagen')).toHaveCount(0)
  })

  test('Umsatz manuell einer gebuchten Forderung zuordnen', async ({ page, request }) => {
    const lauf = `${Date.now()}`
    const rechnungsnummer = `BNK${lauf}`
    const kundenname = `Bankabgleich E2E ${lauf}`
    const kunde = await request.post('/api/v1/crm/customers/', {
      headers: kopf(),
      data: { customer_number: rechnungsnummer, company_name: kundenname, country: 'DE', is_active: true },
    })
    expect(kunde.status(), await kunde.text()).toBe(201)
    const rechnung = await request.post('/api/v1/docflow/', {
      headers: kopf(),
      data: {
        doc_type: 'sales_invoice',
        doc_number: rechnungsnummer,
        customer_id: (await kunde.json()).id,
        idempotency_key: `create-${rechnungsnummer}`,
        items: [{ article_number: 'E2E-SAATGUT', quantity: 1, unit: 'Stk', unit_price: 100, tax_code: '3' }],
      },
    })
    expect(rechnung.status(), await rechnung.text()).toBe(200)
    const { id, version } = await rechnung.json()
    const buchung = await request.post(`/api/v1/docflow/${id}/post`, {
      headers: kopf(),
      data: { idempotency_key: `post-${rechnungsnummer}`, expected_version: version },
    })
    expect(buchung.status(), await buchung.text()).toBe(200)
    const { open_item_id: postenId, journal_entry_id: buchungId } = (await buchung.json()).payload
    expect(postenId).toBeTruthy()
    expect(buchungId).toBeTruthy()

    const konto = await legeBankkontoAn(request, lauf)
    await page.goto('/finance/bank-abgleich')
    const arbeitsbereich = page.getByRole('region', { name: 'Bankabgleich Arbeitsbereich' })
    await arbeitsbereich.getByLabel('Bankkonto').selectOption(konto.id)
    await arbeitsbereich.getByLabel('Kontoauszug').setInputFiles({
      name: `zahlung-${lauf}.csv`,
      mimeType: 'text/csv',
      buffer: Buffer.from([
        'date,amount,reference,remittance_info,debtor_name',
        `${new Date().toISOString().slice(0, 10)},119.00,${rechnungsnummer},${rechnungsnummer},${kundenname}`,
      ].join('\n')),
    })
    await page.getByRole('button', { name: 'Kontoauszug importieren', exact: true }).click()
    const zeile = arbeitsbereich.getByRole('row').filter({ hasText: rechnungsnummer })
    await zeile.getByRole('button', { name: 'Zuordnen' }).click()
    const dialog = page.getByRole('dialog', { name: 'Umsatz zuordnen' })
    const vorschlag = dialog.getByRole('row').filter({ hasText: rechnungsnummer })
    await vorschlag.getByRole('button', { name: 'Zuordnen' }).click()
    await expect(dialog).toBeHidden()
    await expect(zeile.getByRole('cell', { name: 'MATCHED', exact: true })).toBeVisible()
    await expect(arbeitsbereich.getByText('Offene Zuordnungen: 0')).toBeVisible()

    const posten = await request.get(`/api/v1/finance/open-items/${postenId}`, { headers: kopf() })
    expect(posten.status(), await posten.text()).toBe(200)
    const ausgeglichen = await posten.json()
    expect(ausgeglichen.op_status).toBe('geschlossen')
    expect(Number(ausgeglichen.offen)).toBe(0)
  })

})
