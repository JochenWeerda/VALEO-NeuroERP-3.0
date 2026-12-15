import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import ArtikelmerkmalePage from '@/pages/lager/merkmale'
import ArtikelvorlagenPage from '@/pages/lager/artikelvorlagen'
import ArtikelvorlagenVorschauPage from '@/pages/lager/artikelvorlagen-vorschau'

vi.mock('@/components/mask-builder/NativeListPage', () => ({
  NativeListPage: ({ screenId, testId }: { screenId: string; testId: string }) => (
    <div data-testid={testId}>{screenId}</div>
  ),
}))

describe('Artikelvorlagen-Listen (ADR artikelvarianten-katalogquellen-20261215, A2a)', () => {
  it.each([
    ['lager/merkmale', ArtikelmerkmalePage],
    ['lager/artikelvorlagen', ArtikelvorlagenPage],
    ['lager/artikelvorlagen-vorschau', ArtikelvorlagenVorschauPage],
  ])('%s rendert seine ScreenDefinition', (screenId, Seite) => {
    render(<Seite />)
    expect(screen.getByTestId(`screen-${screenId}`)).toHaveTextContent(screenId)
  })
})
