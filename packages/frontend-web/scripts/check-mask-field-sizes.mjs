import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'
import { build } from 'vite'

const sizes = ['micro', 'xs', 'sm', 'md', 'lg', 'xl', 'wide', 'full', 'adaptive']
const result = await build({
  configFile: false, publicDir: false, resolve: { alias: { '@': resolve('src') } },
  plugins: [{
    name: 'field-size-fixture',
    resolveId(id) { return id === 'field-size-entry' ? id : null },
    load(id) {
      if (id !== 'field-size-entry') return
      return `
        import {compileRenderPlanFromScreenDefinition as compile} from '@/components/mask-builder/render-plan/schema-compiler'
        import '@/styles/field-sizes.css'
        const fields = ${JSON.stringify(sizes)}.map((fieldSize, index) => ({key:'f'+index,label:fieldSize,type:'text',fieldSize}))
        const plan = compile({schemaVersion:1,id:'test/field-sizes',title:'Feldgroessen',mode:'detail',domain:'inventory',fields})
        document.body.innerHTML = ${JSON.stringify(sizes)}.map((fieldSize, index) =>
          '<div data-meridian-field="f'+index+'" data-field-size="'+plan.fieldsByKey['f'+index].fieldSize+'"><input value="0123456789"></div>'
        ).join('')
      `
    },
  }],
  build: { write: false, cssCodeSplit: false, rollupOptions: { input: 'field-size-entry' } },
})

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 800 } })
  await page.setContent('<style>body{font:16px monospace;margin:8px} [data-meridian-field]{margin-block:2px} input{box-sizing:border-box;width:100%}</style><body></body>')
  await page.addStyleTag({ content: result.output.find(file => file.fileName.endsWith('.css')).source })
  await page.addScriptTag({ content: result.output.find(file => file.isEntry).code, type: 'module' })
  await page.locator('[data-field-size="full"]').waitFor()

  const desktop = await page.locator('[data-meridian-field]').evaluateAll(nodes => nodes.map(node => Math.round(node.getBoundingClientRect().width)))
  assert.ok(desktop[0] < desktop[2] && desktop[2] < desktop[3] && desktop[3] < desktop[5] && desktop[5] < desktop[6])
  assert.equal(desktop[7], 1184)

  await page.setViewportSize({ width: 390, height: 740 })
  const mobile = await page.locator('[data-meridian-field]').evaluateAll(nodes => nodes.map(node => Math.round(node.getBoundingClientRect().width)))
  assert.deepEqual(new Set(mobile), new Set([374]))
  console.log('Nine semantic sizes and mobile full-width fallback passed')
} finally {
  await browser.close()
}
