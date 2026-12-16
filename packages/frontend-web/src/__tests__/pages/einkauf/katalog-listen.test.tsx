import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/components/mask-builder/NativeListPage', () => ({
  NativeListPage: ({ screenId, testId }: { screenId: string; testId?: string }) => (
    <div data-testid={testId}>{screenId}</div>
  ),
}))

import KatalogAbgleichPage from '@/pages/einkauf/katalog-abgleich'
import KatalogAenderungsvorschlaegePage from '@/pages/einkauf/katalog-aenderungsvorschlaege'
import KatalogDateiquellenPage from '@/pages/einkauf/katalog-dateiquellen'
import KatalogLieferantenpreisePage from '@/pages/einkauf/katalog-lieferantenpreise'
import KatalogSortengebuehrenPage from '@/pages/einkauf/katalog-sortengebuehren'
import KatalogEintraegePage from '@/pages/einkauf/katalog-eintraege'
import KatalogImportlaeufePage from '@/pages/einkauf/katalog-importlaeufe'
import KatalogRechteanfragenPage from '@/pages/einkauf/katalog-rechteanfragen'
import KatalogquellenPage from '@/pages/einkauf/katalogquellen'
import PsmFaelligPage from '@/pages/einkauf/psm-faellig'
import PsmFristenPage from '@/pages/einkauf/psm-fristen'

describe('Katalogmasken', () => {
  it.each([
    ['einkauf/katalogquellen', KatalogquellenPage],
    ['einkauf/katalog-importlaeufe', KatalogImportlaeufePage],
    ['einkauf/katalog-eintraege', KatalogEintraegePage],
    ['einkauf/katalog-rechteanfragen', KatalogRechteanfragenPage],
    ['einkauf/katalog-dateiquellen', KatalogDateiquellenPage],
    ['einkauf/katalog-abgleich', KatalogAbgleichPage],
    ['einkauf/katalog-aenderungsvorschlaege', KatalogAenderungsvorschlaegePage],
    ['einkauf/katalog-lieferantenpreise', KatalogLieferantenpreisePage],
    ['einkauf/katalog-sortengebuehren', KatalogSortengebuehrenPage],
    ['einkauf/psm-fristen', PsmFristenPage],
    ['einkauf/psm-faellig', PsmFaelligPage],
  ])('%s rendert die Listenmaske aus der ScreenDefinition', (screenId, Seite) => {
    render(<Seite />)
    expect(screen.getByTestId(`screen-${screenId}`)).toHaveTextContent(screenId)
  })
})
