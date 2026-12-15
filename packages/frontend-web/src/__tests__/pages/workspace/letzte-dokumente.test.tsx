import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  del: vi.fn(), toast: vi.fn(), invalidate: vi.fn(),
  onAction: undefined as undefined | ((key: string, row: Record<string, unknown>) => unknown),
}))
vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: (props: Record<string, unknown>) => {
    mocks.onAction = props.onAction as typeof mocks.onAction
    return <div data-testid={String(props.testId)} data-screen-id={String(props.screenId)} />
  },
}))
vi.mock('@tanstack/react-query', () => ({ useQueryClient: () => ({ invalidateQueries: mocks.invalidate }) }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: mocks.toast }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { delete: mocks.del } }))

import LetzteDokumentePage from '@/pages/workspace/letzte-dokumente'

describe('LetzteDokumentePage', () => {
  beforeEach(() => { mocks.del.mockReset(); mocks.toast.mockReset() })

  it('uses the central native runtime', () => {
    render(<LetzteDokumentePage />)
    expect(screen.getByTestId('letzte-dokumente')).toHaveAttribute(
      'data-screen-id',
      'workspace/letzte-dokumente',
    )
  })

  it('entfernt ueber den deklarierten DELETE-Weg und laedt die Liste neu', async () => {
    mocks.del.mockResolvedValue({ status: 204 })
    render(<LetzteDokumentePage />)
    await mocks.onAction?.('remove', { id: 'r-1' })
    await vi.waitFor(() => expect(mocks.del).toHaveBeenCalledWith('/api/v1/recent-documents/r-1'))
    await vi.waitFor(() => expect(mocks.invalidate).toHaveBeenCalled())
  })

  it('zeigt einen Fehler, statt ihn zu verschlucken', async () => {
    mocks.del.mockRejectedValue(new Error('offline'))
    render(<LetzteDokumentePage />)
    await mocks.onAction?.('remove', { id: 'r-1' })
    await vi.waitFor(() => expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ variant: 'destructive' })))
  })
})
