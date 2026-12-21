import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/components/mask-builder/NativeListPage', () => ({
  NativeListPage: ({ screenId, testId }: { screenId: string; testId?: string }) => (
    <div data-testid={testId}>{screenId}</div>
  ),
}))

import SaatgutAufzeichnungenPage from '@/pages/agrar/saatgut/aufzeichnungen'

describe('Saatgut-Aufzeichnungen (SaatAufzV)', () => {
  it('rendert die Listenmaske aus der ScreenDefinition', () => {
    render(<SaatgutAufzeichnungenPage />)
    expect(screen.getByTestId('screen-agrar/saatgut/aufzeichnungen')).toHaveTextContent('agrar/saatgut/aufzeichnungen')
  })
})
