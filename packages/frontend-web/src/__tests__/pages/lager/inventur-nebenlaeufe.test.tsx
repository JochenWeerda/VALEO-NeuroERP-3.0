import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

const { get, post, toast } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), toast: vi.fn() }))
let run: (key: string, row: Record<string, unknown>) => Promise<void>
afterEach(() => {
  vi.restoreAllMocks()
  vi.clearAllMocks()
})

vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: (props: Record<string, unknown>) => {
    run = props.onAction as typeof run
    return <div data-testid={String(props.testId)} data-screen-id={String(props.screenId)} />
  },
}))
vi.mock('@tanstack/react-query', () => ({ useQueryClient: () => ({ invalidateQueries: vi.fn() }) }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { get, post } }))

import InventurNebenlaeufePage from '@/pages/lager/inventur-nebenlaeufe'

describe('InventurNebenlaeufePage', () => {
  it('uses the central native mask runtime', () => {
    render(<InventurNebenlaeufePage />)
    expect(screen.getByTestId('inventur-nebenlaeufe')).toHaveAttribute('data-screen-id', 'lager/inventur-nebenlaeufe')
  })
})

const revision = 'a'.repeat(64)
const receipt = { success: true, mode: 'execute', actionKey: 'create_count_sheet', affectedIds: ['sheet-1'] }
function prepareSheet() {
  vi.spyOn(window, 'prompt').mockReturnValueOnce('count-1').mockReturnValueOnce('Jahresinventur')
  get.mockResolvedValue({ data: { inventory_count_id: 'count-1', revision } })
  render(<InventurNebenlaeufePage />)
}

it.each([
  ['Zaehlliste erzeugt', 'Zählliste erzeugt'],
  ['Zaehlliste bereits erzeugt', 'Zählliste bereits vorhanden'],
  ['Andere Rückmeldung', 'Zählliste bestätigt'],
])('confirms the count sheet for %s', async (summary, title) => {
  prepareSheet()
  post.mockResolvedValue({ data: { ...receipt, summary } })
  await run('create_count_sheet', {})
  expect(post).toHaveBeenCalledWith('/api/v1/inventory/auxiliary/actions/create_count_sheet', {
    inventory_count_id: 'count-1', expected_revision: revision,
    _auditReason: 'Jahresinventur', _idempotencyKey: expect.any(String),
  })
  expect(toast).toHaveBeenCalledWith({ title, description: 'Zähllisten-ID: sheet-1' })
})

it.each([{ mode: 'dryRun' }, { actionKey: 'create_control' }, { affectedIds: [] }, { affectedIds: ['a', 'b'] }])(
  'keeps the retry key after an ambiguous receipt %j', async invalid => {
    prepareSheet()
    post.mockResolvedValueOnce({ data: { ...receipt, ...invalid } }).mockResolvedValueOnce({ data: receipt })
    await run('create_count_sheet', {})
    expect(toast).toHaveBeenCalledWith(expect.objectContaining({ variant: 'destructive' }))
    vi.mocked(window.prompt).mockReturnValueOnce('count-1').mockReturnValueOnce('Jahresinventur')
    await run('create_count_sheet', {})
    expect(post.mock.calls[1][1]._idempotencyKey).toBe(post.mock.calls[0][1]._idempotencyKey)
  },
)
