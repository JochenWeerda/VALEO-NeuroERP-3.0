import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'
import { build } from 'vite'

const result = await build({
  configFile: false, publicDir: false, resolve: { alias: { '@': resolve('src') } },
  esbuild: { jsx: 'automatic' },
  plugins: [{
    name: 'mask-density-fixture',
    resolveId(id) { return id === 'density-entry' ? id : null },
    load(id) {
      if (id !== 'density-entry') return
      return `
        import {createElement as h} from 'react'
        import {createRoot} from 'react-dom/client'
        import {compileRenderPlanFromScreenDefinition as compile} from '@/components/mask-builder/render-plan/schema-compiler'
        import {VirtualDataTable} from '@/components/ui/VirtualDataTable'
        import '@/styles/density.css'
        const sections = []
        for (const density of ['comfortable','compact','expertDense']) {
          for (const allowed of [false,true]) {
            const plan = compile({
              schemaVersion:1, id:'finance/items', title:'Posten', mode:'list', domain:'finance',
              layout:{density}, tables:[{key:'items', label:'Posten', columns:[{key:'id',label:'ID'}],
                rowActions:[{key:'edit', label:'Bearbeiten', permission:'edit'}]}]
            }, { permissions:allowed ? ['edit'] : [], roleHash: String(allowed) })
            const table = plan.tablesByKey.items
            sections.push(h('section', {key:density+allowed, 'data-density': plan.shell.density,
              'data-actions':table.rowActions.length, 'data-height':table.rowHeight},
              h(VirtualDataTable,{columns:table.columns, data:[{id:'A'}],rowHeight:table.rowHeight,fitToContent:true})))
          }
        }
        createRoot(document.body).render(sections)
      `
    },
  }],
  build: { write: false, cssCodeSplit: false, rollupOptions: { input: 'density-entry' } },
})
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
try {
  const page = await browser.newPage()
  page.on('pageerror', error => console.error(error.message))
  await page.setContent('<style>body{--table-row-height:99px}</style><body></body>')
  await page.addStyleTag({ content: result.output.find(f => f.fileName.endsWith('.css')).source })
  await page.addScriptTag({ content: result.output.find(f => f.isEntry).code, type: 'module' })
  await page.locator('[aria-rowindex="2"]').nth(5).waitFor({ timeout: 5000 })
  const values = await page.locator('section').evaluateAll(nodes => nodes.map(node => {
    const row = node.querySelector('[aria-rowindex="2"]')
    const css = getComputedStyle(row)
    return [node.dataset.density, Number(node.dataset.actions), Number(node.dataset.height),
      row.getBoundingClientRect().height, ...['--control-height','--field-gap','--table-row-height']
        .map(name => css.getPropertyValue(name).trim())]
  }))
  assert.deepEqual(values, [
    ['comfortable',0,52,52,'40px','12px','44px'], ['comfortable',1,52,52,'40px','12px','44px'],
    ['compact',0,44,44,'34px','8px','36px'], ['compact',1,52,52,'34px','8px','36px'],
    ['expertDense',0,36,36,'30px','6px','32px'], ['expertDense',1,52,52,'30px','6px','32px'],
  ])
  console.log('Six density and permission combinations passed')
} finally { await browser.close() }
