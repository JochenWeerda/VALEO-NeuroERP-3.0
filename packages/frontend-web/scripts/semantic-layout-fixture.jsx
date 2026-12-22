import { resolveScrollPolicy } from '@/components/mask-builder/scroll-policy'
import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import { compileRenderPlanFromScreenDefinition as compile } from '@/components/mask-builder/render-plan/schema-compiler'
import { suggestLayout } from '@/components/mask-builder/render-plan/layout-optimizer'
import { FastFormRenderer } from '@/components/mask-builder/renderers/FastFormRenderer'
import { FormStateContext } from '@/components/mask-builder/runtime/FormStateContext'
import { auditFields } from '../tests/e2e/field-audit'
import { auditScroll } from '../tests/e2e/scroll-audit'
import '@/index.css'

const root = createRoot(document.querySelector('#form'))
const fields = [
  { key: 'belegnummer', label: 'Belegnummer', type: 'text' },
  { key: 'menge', label: 'Menge', type: 'quantity', unit: 'kg' },
  { key: 'einheit', label: 'ME', type: 'text' },
  { key: 'lieferdatum', label: 'Lieferdatum', type: 'date' },
]
window.inspectExample = () => [...auditFields(document.querySelector('main')), ...auditScroll(document.querySelector('main'))]
window.renderExample = ({ write, count }) => {
  const plan = compile({
    id: 'test/layout', schemaVersion: 1, title: 'Auftrag', mode: 'detail', domain: 'inventory',
    fields: fields.map(field => ({ ...field, readOnly: !write })),
    tables: [{ key: 'lines', label: 'Positionen', columns: [{ key: 'item', label: 'Artikel' }] }],
    layout: { scrollPolicy: { ...resolveScrollPolicy({}), verticalOwner: 'page' } },
  }, { permissions: write ? ['write'] : [], featureFlags: { semanticLayout: true } })
  const layout = suggestLayout(plan, innerWidth, 400, { lines: count })
  const state = { setValue() {}, fieldErrors: { menge: [{ severity: 'blocking', message: 'Menge prüfen' }] } }
  flushSync(() => root.render(<FormStateContext.Provider value={state}>
    <FastFormRenderer fieldKeys={plan.rootFieldKeys} fieldsByKey={plan.fieldsByKey} voiceEnabled={false}
      className="flex flex-wrap gap-3" payload={{ belegnummer: 'AB-2026-123456789', menge: '12500', einheit: 'kg', lieferdatum: '2026-12-21' }} />
    <table><tbody>{Array.from({ length: count }, (_, i) =>
      <tr key={i} style={{ height: plan.tablesByKey.lines.rowHeight }}><td>Position {i + 1}</td></tr>)}</tbody></table>
  </FormStateContext.Provider>))
  if (document.querySelector('tbody').offsetHeight !== layout.tables[0].height) throw Error('table height')
}
