/**
 * Bankabgleich und Zahlungszuordnung (FIBU-BNK-02, FIBU-AR-03) gegen den echten Stack.
 *
 * Die Workbench `finance/bank-abgleich` prüft Import, Vorschlagsdialog, Kennzahlen und Saldenvergleich.
 * Für die bestätigte Zuordnung fehlt noch ein Ende-zu-Ende-Fall mit einem echten offenen Posten.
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

  test('Umsatz manuell einem offenen Posten zuordnen', async ({ page }) => {
    test.fixme(true, 'M3-BANK-ZUORDNUNG-UI: Einen offenen Posten und dazu passenden Bankumsatz anlegen.')
    await page.goto('/finance/bank-abgleich')
    const zeile = page.getByRole('region', { name: 'Bankabgleich Arbeitsbereich' }).locator('tbody tr').first()
    await zeile.getByRole('button', { name: 'Zuordnen' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByRole('table')).toBeVisible()
    await dialog.getByRole('button', { name: 'Zuordnen' }).first().click()
    await expect(zeile).toContainText('MATCHED')
  })

})
