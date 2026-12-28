import test from 'node:test'
import assert from 'node:assert/strict'
import { exampleResponse } from './handbuch-examples.ts'

test('two clearly labelled example lists and consistent totals', () => {
  for (const path of ['pos/klaerfaelle', 'billing-batches']) {
    const result = exampleResponse('/api/v1/' + path)
    assert.equal(result.total, 2)
    assert.equal(result.items.length, result.total)
    for (const row of result.items) assert.match(row.beleg ?? row.batch_number, /^DEMO-/)
  }
  const summary = exampleResponse('/api/v1/billing-batches/summary')
  assert.equal(summary.draft + summary.validated, 2)
  assert.equal(exampleResponse('/api/v1/billing-batches/lines').total, 0)
})

test('no mock for other routes or commands', () => {
  for (const path of ['/api/v1/crm', '/api/v1/billing-batches/1/actions/release', '/api/v1/pos/klaerfaelle/1/erledigen'])
    assert.equal(exampleResponse(path), undefined)
})
