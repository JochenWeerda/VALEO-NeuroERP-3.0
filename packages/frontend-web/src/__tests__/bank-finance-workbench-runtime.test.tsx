import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { compileRenderPlanFromScreenDefinition } from '@/components/mask-builder/render-plan/schema-compiler'
import { validateScreenDefinition, type ScreenDefinition } from '@/components/mask-builder/schema'
import { FinanceWorkbench } from '@/components/mask-builder/specialized/finance/finance-workbench'
import { UniversalMaskRenderer } from '@/components/mask-builder/UniversalMaskRenderer'
import { apiClient } from '@/lib/api-client'
import fixtures from './fixtures/finance-workbenches.json'

vi.mock('@/components/mask-builder/specialized/intake/domain-data', () => ({ useDomainIdentity: () => ({ tenantId: 't1', actor: 'u1' }) }))
vi.mock('@/features/finance/useBankOptions', () => ({ useBankOptions: () => ({
  data: [{ id: 'konto', account_number: '1000', bank_name: 'Testbank' }],
}) }))
vi.mock('@/lib/api-client', () => ({ apiClient: {
  get: vi.fn().mockResolvedValue({ data: { items: [] } }),
  post: vi.fn(),
} }))
const schemas = fixtures as unknown as ScreenDefinition[]
const provider = (child: JSX.Element) => <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{child}</QueryClientProvider>

describe('native Finance-Workbench-Verträge', () => {
  it.each(schemas)('kompiliert $id mit festem Fachvertrag und gefilterten Aktionen', schema => {
    expect(validateScreenDefinition(schema)).toEqual([])
    const plan = compileRenderPlanFromScreenDefinition(schema, { permissions: [] })
    expect(plan.specialized).toEqual({ type: 'finance_workbench', id: schema.id })
    expect(plan.shell.tableProfile).toBe('financial')
    expect(plan.actions.every(action => !['import', 'validate', 'run', 'sendEmail', 'sendPost'].includes(action.key))).toBe(true)
    const permissions = (schema.actions ?? []).flatMap(action => action.permission ? [action.permission] : [])
    const granted = compileRenderPlanFromScreenDefinition(schema, { permissions, roleHash: 'finance-write' })
    expect(granted.actions.length).toBe(schema.actions?.length)
  })
  it('rendert Bank über den zentralen Renderer und verbirgt generische Feldduplikate', () => {
    const schema = schemas[0]
    const plan = compileRenderPlanFromScreenDefinition(schema, { permissions: [], roleHash: 'bank-readonly' })
    render(provider(<UniversalMaskRenderer plan={plan} />))
    expect(screen.getByRole('region', { name: 'Bankabgleich Arbeitsbereich' })).toBeInTheDocument()
    expect(screen.getAllByLabelText('Bankkonto')).toHaveLength(1)
  })
  it('leitet berechtigte Kopfaktionen über den gemeinsamen Renderer weiter', () => {
    const schema = schemas[0]
    const permissions = (schema.actions ?? []).flatMap(action => action.permission ? [action.permission] : [])
    const plan = compileRenderPlanFromScreenDefinition(schema, { permissions, roleHash: 'bank-dispatch' })
    const dispatch = vi.fn()
    render(provider(<UniversalMaskRenderer plan={plan} onAction={dispatch} />))
    fireEvent.click(screen.getByRole('button', { name: 'Kontoauszug importieren' }))
    expect(dispatch).toHaveBeenCalledWith('import', expect.any(Object))
  })
  it('sperrt bei entferntem Pflichtfeld die Fachoberfläche', () => {
    const schema = schemas[0]
    const plan = compileRenderPlanFromScreenDefinition(schema, { permissions: [], roleHash: 'hidden-field' })
    plan.fieldsByKey.kontoId = { ...plan.fieldsByKey.kontoId, visible: false }
    render(provider(<FinanceWorkbench contract={plan.specialized!} plan={plan} />))
    expect(screen.getByRole('alert')).toHaveTextContent('ausgeblendeten Pflichtbereichen')
    expect(screen.queryByLabelText('Bankkonto')).not.toBeInTheDocument()
  })
  it('bestätigt einen offenen Posten über den transaktionalen Zahlungsabgleich', async () => {
    const schema = schemas[0]
    const permissions = (schema.actions ?? []).flatMap(action => action.permission ? [action.permission] : [])
    const plan = compileRenderPlanFromScreenDefinition(schema, { permissions, roleHash: 'bank-match' })
    vi.mocked(apiClient.post, { partial: true }).mockResolvedValueOnce({ data: {
      statement_id: 'auszug', imported_lines: 1, opening_balance: '0', closing_balance: '42',
      lines: [{ id: 'auszug-L1', booking_date: '2026-11-02', amount: '42', status: 'UNMATCHED' }],
    } }).mockResolvedValueOnce({ data: { payment_id: 'auszug-L1', matched_op_id: 'op-1' } })
    vi.mocked(apiClient.get, { partial: true }).mockImplementation(async url => ({
      data: url.includes('match-suggestions')
        ? [{ op_id: 'op-1', document_number: 'RE-42', open_amount: '42', currency: 'EUR' }]
        : { total_lines: 1, auto_matched_lines: 0 },
    }))
    render(provider(<UniversalMaskRenderer plan={plan} />))
    fireEvent.change(screen.getByLabelText('Bankkonto'), { target: { value: 'konto' } })
    fireEvent.change(screen.getByLabelText('Kontoauszug'), {
      target: { files: [new File(['date,amount'], 'auszug.csv')] },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Kontoauszug importieren' }))
    const rowAction = await screen.findByRole('button', { name: 'Zuordnen', exact: true })
    await waitFor(() => expect(rowAction).toBeEnabled())
    fireEvent.click(rowAction)
    const dialog = await screen.findByRole('dialog', { name: 'Umsatz zuordnen' })
    await within(dialog).findByText('RE-42')
    const confirm = within(dialog).getByRole('button', { name: 'Zuordnen', exact: true })
    await waitFor(() => expect(confirm).toBeEnabled())
    fireEvent.click(confirm)
    expect(await screen.findByText('MATCHED')).toBeVisible()
    expect(apiClient.post).toHaveBeenLastCalledWith('/api/v1/finance/payments/match/auszug-L1?op_id=op-1&match_type=MANUAL')
  })
  it('verwirft eine fremde Fachbindung', () => {
    const schema = { ...schemas[0], specialized: { type: 'finance_workbench', id: 'mahnwesen/mahnlauf' } } as ScreenDefinition
    expect(() => compileRenderPlanFromScreenDefinition(schema)).toThrow('Invalid native specialized contract')
  })
})

