import assert from 'node:assert/strict'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'
import { build } from 'vite'

const result = await build({
  configFile: false, publicDir: false, resolve: { alias: { '@': resolve('src') } },
  esbuild: { jsx: 'automatic' },
  plugins: [{
    name: 'scroll-fixture',
    resolveId(id) { return id === 'scroll-entry' ? id : null },
    load(id) {
      if (id !== 'scroll-entry') return
      return `
        import {createElement as h, useRef} from 'react'
        import {createRoot} from 'react-dom/client'
        import {VirtualDataTable} from '@/components/ui/VirtualDataTable'
        import {useMaskScroll} from '@/components/mask-builder/runtime/useMaskScroll'
        import {resolveScrollPolicy} from '@/components/mask-builder/scroll-policy'
        import {auditScroll} from '/tests/e2e/scroll-audit.ts'
        window.audit = auditScroll
        function Invoice({count}) {
          const ref = useRef(null)
          useMaskScroll(ref, 'invoice', resolveScrollPolicy({mode:'list',tables:[{key:'lines'}]}))
          return h('main',{ref,'data-screen-definition':'invoice'},
            h('header',null,'Rechnung R1 · Kunde A'),
            h('div',{'data-scroll-table':'lines'}, h(VirtualDataTable,{
              columns:[{key:'id',label:'Position',width:1000}],
              data:Array.from({length:count},(_,i)=>({id:String(i+1)}))
            })),
            h('footer',null,'Summe 150 € · Abschließen'))
        }
        const root = createRoot(document.body)
        window.show = count => root.render(h(Invoice,{count,key:count}))
        window.show(1)
      `
    },
  }],
  build: { write: false, cssCodeSplit: false, rollupOptions: { input: 'scroll-entry' } },
})
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
try {
  const page = await browser.newPage({ viewport: { width: 900, height: 800 } })
  page.setDefaultTimeout(5000)
  await page.setContent('<style>body{margin:0}.relative{position:relative}.absolute{position:absolute}.overflow-auto{overflow:auto}.overflow-y-auto{overflow-y:auto}.overflow-x-auto{overflow-x:auto}.overflow-x-hidden{overflow-x:hidden}.grid{display:grid}header,footer{height:90px}</style>')
  await page.addStyleTag({ content: result.output.find(f => f.fileName.endsWith('.css')).source })
  await page.addScriptTag({ content: result.output.find(f => f.isEntry).code, type: 'module' })
  await page.waitForFunction(() => !!window.show)
  for (const count of [1, 5, 12, 150]) {
    await page.evaluate(n => window.show(n), count)
    await page.locator('[aria-rowcount="' + (count + 1) + '"]').waitFor()
    await page.locator('[data-mask-scroll="table"]').waitFor()
    const body = page.locator('[data-scroll-body]')
    if (count <= 5) {
      assert.ok(await body.evaluate((el, n) => el.clientHeight <= n * 52 + 1 && el.scrollHeight <= el.clientHeight + 1, count))
    }
    assert.deepEqual(await page.evaluate(() => window.audit(document.querySelector('main'))), [])
    console.log(count, 'rows OK')
  }
  for (const [width, height, owner] of [[900,800,'table'],[900,320,'page'],[390,740,'page'],[900,800,'table']]) {
    await page.setViewportSize({ width, height })
    await page.locator('[data-mask-scroll="' + owner + '"]').waitFor()
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const findings = await page.evaluate(() => window.audit(document.querySelector('main')))
    assert.deepEqual(findings, [])
    await page.evaluate(() => {
      const area = document.querySelector('[data-vertical-owner]') ?? document.scrollingElement
      area.scrollTop = area.scrollHeight
    })
    await page.getByText('150', { exact: true }).first().waitFor()
    assert.ok(await page.locator('footer').evaluate(el => el.getBoundingClientRect().bottom <= innerHeight + 1))
    await page.evaluate(() => window.scrollTo(0,0))
    console.log(width, height, owner, 'OK')
  }
  const errors = await page.evaluate(() => {
    const root = document.createElement('section')
    document.body.replaceChildren(root)
    root.innerHTML = '<div style="height:120px;overflow:auto"><div style="height:60px;overflow:auto" data-vertical-owner><div style="height:200px"></div></div><div style="height:200px;width:200vw"></div></div>'
    root.style.width = '200vw'
    const issues = window.audit(root)
    root.innerHTML = '<input><div style="position:fixed;inset:0"></div><div style="position:fixed;inset:0"></div>'
    root.querySelector('input').focus()
    root.setAttribute('role','dialog')
    return [...issues, ...window.audit(root)]
  })
  for (const rule of ['single_vertical_scroll_owner', 'no_nested_scroll', 'no_page_horizontal_overflow',
    'focused_field_visible', 'sticky_regions_no_overlap', 'scroll_fallback_available', 'modal_background_locked']) {
    assert.ok(errors.includes(rule), rule)
  }
  console.log('Seven negative controls OK')
} finally { await browser.close() }
