import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/components/mask-builder/NativeListPage', () => ({
  NativeListPage: ({ screenId, testId }: { screenId: string; testId?: string }) => (
    <div data-testid={testId}>{screenId}</div>
  ),
}))

import DauerauftraegeListePage from '@/pages/verkauf/dauerauftraege-liste'

describe('Dauerauftragsliste', () => {
  it('rendert die Listenmaske aus der ScreenDefinition', () => {
    render(<DauerauftraegeListePage />)
    expect(screen.getByTestId('screen-verkauf/dauerauftraege-liste')).toHaveTextContent('verkauf/dauerauftraege-liste')
  })
})
