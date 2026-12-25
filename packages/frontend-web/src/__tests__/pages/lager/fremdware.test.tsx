import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'

vi.mock('@/components/mask-builder/UniversalNativeCockpitPage', () => ({
  UniversalNativeCockpitPage: (props: Record<string, unknown>) => <div data-testid={String(props.testId)} data-screen-id={String(props.screenId)} />,
}))
vi.mock('@tanstack/react-query', () => ({ useQueryClient: () => ({ invalidateQueries: vi.fn() }) }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast: vi.fn() }) }))
vi.mock('@/lib/api-client', () => ({ apiClient: { post: vi.fn() } }))
vi.mock('@/pages/lager/empfangsschein-dialog', () => ({
  EmpfangsscheinDialog: (props: { open: boolean }) => <div data-testid="empfangsschein-dialog-mock" data-open={String(props.open)} />,
}))

import FremdwarePage from '@/pages/lager/fremdware'

describe('FremdwarePage', () => {
  it('uses the central native mask runtime', () => {
    render(<FremdwarePage />)
    expect(screen.getByTestId('fremdware')).toHaveAttribute('data-screen-id', 'lager/fremdware')
  })

  it('oeffnet die Erfassung des Empfangsscheins', () => {
    render(<FremdwarePage />)
    // Geschlossen nicht eingehaengt: keine Lagerabfrage beim Laden der Seite.
    expect(screen.queryByTestId('empfangsschein-dialog-mock')).toBeNull()
    fireEvent.click(screen.getByTestId('empfangsschein-erfassen'))
    expect(screen.getByTestId('empfangsschein-dialog-mock')).toHaveAttribute('data-open', 'true')
  })
})
