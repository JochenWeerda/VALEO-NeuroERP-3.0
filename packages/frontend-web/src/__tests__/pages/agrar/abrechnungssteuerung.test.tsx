import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

const fixture = vi.hoisted(() => ({ params: new URLSearchParams() }))

vi.mock('@/app/routing/typed-router', () => ({ useSearchParams: () => [fixture.params] }))
vi.mock('@/features/screen-studio/HarvestControls', () => ({
  HarvestControls: ({ acceptanceId }: { acceptanceId?: string }) => (
    <p data-testid="controls">Annahme: {acceptanceId ?? 'keine'}</p>
  ),
}))

import Page from '@/pages/agrar/abrechnungssteuerung'

afterEach(cleanup)

describe('EW-07 Abrechnungssteuerung als Fachroute', () => {
  it('belegt die Annahme aus der Ernte-Abrechnung vor', async () => {
    fixture.params = new URLSearchParams({ acceptance_id: 'ANN-2026-0042' })
    render(<Page />)
    expect(await screen.findByTestId('controls')).toHaveTextContent('Annahme: ANN-2026-0042')
  })

  it('oeffnet ohne Annahme fuer die Regelpflege', async () => {
    fixture.params = new URLSearchParams()
    render(<Page />)
    expect(await screen.findByTestId('controls')).toHaveTextContent('Annahme: keine')
  })
})
