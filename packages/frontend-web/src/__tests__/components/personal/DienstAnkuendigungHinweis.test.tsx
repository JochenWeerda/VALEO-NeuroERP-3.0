import { render, screen } from '@testing-library/react'
import { MemoryRouter } from '@/app/routing/test-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Benachrichtigung } from '@/lib/api/betrieb'
import { DienstAnkuendigungHinweis } from '@/components/personal/DienstAnkuendigungHinweis'

let liste: Benachrichtigung[] = []
vi.mock('@/lib/api/betrieb', () => ({ useBenachrichtigungen: () => ({ data: liste }) }))

const ankuendigung = (teil: Partial<Benachrichtigung>): Benachrichtigung => ({
  id: 'a1', titel: 'Beitragsbemessungsgrenze 2027', nachricht: '', typ: 'info',
  zeitstempel: '2027-01-01T00:00:00Z', gelesen: false, ...teil,
})

function zeige(pfad = '/dashboard') {
  return render(
    <MemoryRouter initialEntries={[pfad]}>
      <DienstAnkuendigungHinweis />
    </MemoryRouter>,
  )
}

describe('DienstAnkuendigungHinweis', () => {
  beforeEach(() => {
    liste = []
  })

  it('zeigt nichts ohne offene Ankuendigung (auch fuer Rollen ohne Bezug: Server liefert leer)', () => {
    liste = [ankuendigung({ gelesen: true })]
    zeige()
    expect(screen.queryByTestId('dienst-ankuendigung-hinweis')).toBeNull()
  })

  it('nennt die eine offene Ankuendigung und fuehrt zur Kenntnisnahme', async () => {
    liste = [ankuendigung({})]
    zeige()
    expect(await screen.findByText('Beitragsbemessungsgrenze 2027')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Dienstankündigungen öffnen' }).getAttribute('href'))
      .toBe('/personal/dienst-ankuendigungen')
  })

  it('zaehlt mehrere und warnt bei rueckwirkender Aenderung', async () => {
    liste = [ankuendigung({}), ankuendigung({ id: 'a2', typ: 'warning' }), ankuendigung({ id: 'a3', gelesen: true })]
    zeige()
    expect(await screen.findByText('2 geänderte Lohnparameter')).toBeTruthy()
    expect(screen.getByText(/rückwirkend/)).toBeTruthy()
  })

  it('schweigt auf der Kenntnisnahme-Maske selbst', () => {
    liste = [ankuendigung({})]
    zeige('/personal/dienst-ankuendigungen')
    expect(screen.queryByTestId('dienst-ankuendigung-hinweis')).toBeNull()
  })
})
