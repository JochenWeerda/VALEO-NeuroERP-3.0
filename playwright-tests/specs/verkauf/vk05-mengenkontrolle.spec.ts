import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

// Nur mit einem ausdrücklich benannten Testkunden auf dem gemeinsamen Prüfstand.
test.use({ trace: 'off', video: 'off', screenshot: 'off', recordHar: undefined })

for (const route of ['sales/rechnungen', 'verkauf/rechnungen', 'sales/rechnungen-liste']) {
  test(`@full VK-05 Mengenkontrolle über /${route}`, async ({ page }) => {
    const customer = process.env.VK05_SEARCH
    test.skip(!customer, 'VK05_SEARCH fehlt, keine Browserabnahme')
    const start = process.env.VK05_START
    const end = process.env.VK05_END
    const branch = process.env.VK05_BRANCH ?? '0'
    if (!customer || !start || !end) throw new Error('VK05_SEARCH, VK05_START und VK05_END erforderlich')

    await page.goto('/' + route)
    await page.getByRole('button', { name: 'Sammelfakturierung prüfen' }).click()
    const dialog = page.getByRole('dialog', { name: 'Offene Liefermengen' })
    const preview = dialog.getByRole('button', { name: 'Mengen prüfen' })
    const pdf = dialog.getByRole('button', { name: 'Probedruck als PDF' })
    await expect(preview).toBeDisabled()
    await expect(pdf).toBeDisabled()
    await dialog.getByRole('combobox', { name: 'Kunde' }).fill(customer)
    const option = dialog.getByRole('option')
    await expect(option).toHaveCount(1)
    await option.click()
    const office = dialog.getByLabel('Niederlassung', { exact: false })
    await office.fill(branch)
    await dialog.getByLabel('Belegdatum von').fill(start)
    await dialog.getByLabel('Belegdatum bis').fill(end)

    const endpoint = '/api/v1/sales/o2c/'
    const calls: string[] = []
    page.on('request', request => {
      const path = new URL(request.url()).pathname
      if (path.startsWith(endpoint) && request.method() === 'POST') calls.push(path.slice(endpoint.length))
    })
    const response = page.waitForResponse(r => r.url().endsWith(endpoint + 'invoice-preview') && r.request().method() === 'POST')
    await preview.click()
    const result = await response
    expect(result.status()).toBe(200)
    expect(result.request().postDataJSON()).toMatchObject({ start, end, branch_number: Number(branch) })

    const group = dialog.locator('section').filter({ has: page.getByRole('checkbox').nth(1) }).first()
    const deliveries = group.getByRole('checkbox')
    await deliveries.nth(0).check()
    await deliveries.nth(1).check()
    await expect(group.getByRole('status')).toContainText('2 Lieferscheine ausgewählt')
    await deliveries.nth(0).uncheck()
    await expect(group.getByRole('status')).toContainText('1 Lieferschein ausgewählt')

    const download = page.waitForEvent('download')
    await pdf.click()
    const file = await download
    expect(file.suggestedFilename()).toBe('mengenkontrolle.pdf')
    const bytes = await readFile(await file.path())
    expect(bytes.subarray(0, 5).toString()).toBe('%PDF-')
    expect(bytes.subarray(-32).toString().trimEnd()).toMatch(/%%EOF$/)
    await file.delete()
    await office.fill(branch === '0' ? '1' : '0')
    await expect(dialog.getByRole('checkbox')).toHaveCount(0)
    await expect(pdf).toBeDisabled()
    expect(calls).toEqual(['invoice-preview', 'invoice-control.pdf'])
  })
}
