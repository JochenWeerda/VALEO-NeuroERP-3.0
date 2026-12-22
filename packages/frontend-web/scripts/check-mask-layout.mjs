import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { build } from 'vite'

const result = await build({
  configFile: false, publicDir: false, resolve: { alias: { '@': resolve('src') } },
  esbuild: { jsx: 'automatic' },
  build: { write: false, cssCodeSplit: false, rollupOptions: { input: resolve('scripts/semantic-layout-fixture.jsx'), output: { inlineDynamicImports: true } } },
})
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
try {
  const context = await browser.newContext()
  const page = await context.newPage()
  page.on('pageerror', error => console.error(error))
  await page.route('**/*', route => route.fulfill({ contentType: 'text/html', body: '<!doctype html>' }))
  await page.goto('https://fixture.invalid/')
  await page.setContent('<!doctype html><html lang="de"><head><title>Beleg</title></head><body><main data-mask-scroll="page"><h1>Auftrag</h1><div id="form"></div></main></body></html>')
  await page.addStyleTag({ content: result.output.find(file => file.fileName.endsWith('.css')).source })
  await page.addScriptTag({ content: result.output.find(file => file.isEntry).code, type: 'module' })
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    for (const write of [true, false]) {
      for (const count of [1, 5, 12, 150]) {
        await page.evaluate(args => window.renderExample(args), { write, count })
        assert.equal(await page.locator('[data-field-group="quantity"]').count(), 2)
        assert.equal(await page.locator('input[readonly]').count(), write ? 0 : 4)
        assert.equal(await page.locator('tr').count(), count)
        assert.deepEqual(await page.evaluate(() => window.inspectExample()), [])
        if (count === 1) {
          const form = page.locator("#form > div").first()
          const before = await form.screenshot({ animations: "disabled" })
          await page.evaluate(args => window.renderExample(args), { write, count })
          assert.ok(before.equals(await form.screenshot({ animations: "disabled" })), "unstable form pixels")
        }
        await page.locator('input').first().focus()
        await page.keyboard.press('Tab')
        assert.equal(await page.evaluate(() => document.activeElement.id), 'menge')
        assert.deepEqual(await page.evaluate(() => window.inspectExample()), [])
      }
      const { violations } = await new AxeBuilder({ page }).analyze()
      assert.deepEqual(violations.map(v => v.id), [])
    }
  }
  await page.addStyleTag({ content: '[data-meridian-field]{position:absolute;left:0;top:0} label{display:block;width:1px;overflow:hidden;white-space:nowrap}' })
  const negative = await page.evaluate(() => window.inspectExample())
  assert.ok(negative.some(issue => issue.startsWith('overlap:')))
  assert.ok(negative.some(issue => issue.startsWith('clipped_label:')))
  console.log('24 layout cases, six axe scans and negative controls passed')
} finally {
  await browser.close()
}
