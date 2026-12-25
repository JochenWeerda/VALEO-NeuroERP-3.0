import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import FahrerPage from '@/pages/transporte/fahrer-liste'

const route = vi.hoisted(() => ({ id: undefined as string | undefined, pathname: '/transporte/fahrer' }))

vi.mock('@/app/routing/typed-router', () => ({
  useParams: () => ({ id: route.id }),
  useLocation: () => ({ pathname: route.pathname, search: '', hash: '', state: null, key: 'k' }),
}))

vi.mock('@/components/mask-builder/NativeListPage', () => ({
  NativeListPage: ({ screenId }: { screenId: string }) => <div data-testid="liste">{screenId}</div>,
}))
vi.mock('@/components/mask-builder/UniversalNativeCreatePage', () => ({
  UniversalNativeCreatePage: ({ screenId }: { screenId: string }) => <div data-testid="anlage">{screenId}</div>,
}))
vi.mock('@/components/mask-builder/UniversalNativeDetailPage', () => ({
  UniversalNativeDetailPage: ({ screenId, entityId }: { screenId: string; entityId: string }) => (
    <div data-testid="detail">{`${screenId}:${entityId}`}</div>
  ),
}))

describe('Fahrer-Route (LO-02)', () => {
  beforeEach(() => {
    route.id = undefined
    route.pathname = '/transporte/fahrer'
  })

  it('zeigt ohne Kennung die Liste', () => {
    render(<FahrerPage />)
    expect(screen.getByTestId('liste')).toHaveTextContent('transporte/fahrer')
  })

  it('legt unter /transporte/fahrer/neu im Fahrerstamm an', () => {
    route.pathname = '/transporte/fahrer/neu'
    render(<FahrerPage />)
    expect(screen.getByTestId('anlage')).toHaveTextContent('transporte/fahrer-detail')
  })

  it('zeigt einen bestehenden Fahrer im Fahrerstamm', () => {
    route.id = 'f-1'
    route.pathname = '/transporte/fahrer/f-1'
    render(<FahrerPage />)
    expect(screen.getByTestId('detail')).toHaveTextContent('transporte/fahrer-detail:f-1')
  })
})
