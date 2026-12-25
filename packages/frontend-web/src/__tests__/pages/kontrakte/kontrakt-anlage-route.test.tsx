import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import KontraktDetailRoute from '@/pages/kontrakte/KontraktDetailRoute'
import KontraktAnlagePage from '@/pages/kontrakte/kontrakt-anlage'

const route = vi.hoisted(() => ({ id: 'neu' as string | undefined }))

vi.mock('@/app/routing/typed-router', () => ({
  useParams: () => ({ id: route.id }),
  useSearchParams: () => [new URLSearchParams()],
}))
vi.mock('@/components/mask-builder/UniversalNativeCreatePage', () => ({
  UniversalNativeCreatePage: ({ screenId }: { screenId: string }) => <div data-testid="anlage">{screenId}</div>,
}))
vi.mock('@/components/mask-builder/UniversalNativeDetailPage', () => ({
  UniversalNativeDetailPage: ({ entityId }: { entityId: string }) => <div data-testid="detail">{entityId}</div>,
}))
vi.mock('@/pages/kontrakte/FrmKontraktDetail', () => ({
  default: () => <div data-testid="legacy">Absicherungsliste</div>,
}))

describe('Kontrakt-Anlage (KS-01)', () => {
  it('kontrakte/neu legt in der nativen Kontraktmaske an', () => {
    render(<KontraktAnlagePage />)
    expect(screen.getByTestId('anlage')).toHaveTextContent('agrar/kontrakte')
  })

  it('kontrakte/:id mit neu zeigt die Anlage statt der Absicherungsliste', async () => {
    route.id = 'neu'
    render(<KontraktDetailRoute />)
    expect(await screen.findByTestId('anlage')).toHaveTextContent('agrar/kontrakte')
    expect(screen.queryByTestId('legacy')).toBeNull()
  })

  it('ein bestehender Kontrakt oeffnet die Detailmaske', () => {
    route.id = 'k-1'
    render(<KontraktDetailRoute />)
    expect(screen.getByTestId('detail')).toHaveTextContent('k-1')
  })
})
