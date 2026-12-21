import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/components/mask-builder/NativeListPage', () => ({
  NativeListPage: ({ screenId, testId }: { screenId: string; testId?: string }) => (
    <div data-testid={testId}>{screenId}</div>
  ),
}))

import SaatgutLizenzabrechnungPage from '@/pages/agrar/saatgut/lizenzabrechnung'

describe('Saatgut-Lizenzabrechnung', () => {
  it('rendert die Listenmaske aus der ScreenDefinition', () => {
    render(<SaatgutLizenzabrechnungPage />)
    expect(screen.getByTestId('screen-agrar/saatgut/lizenzabrechnung')).toHaveTextContent('agrar/saatgut/lizenzabrechnung')
  })
})
