import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from '@/app/routing/test-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Benachrichtigung } from '@/lib/api/betrieb'
import type { DienstAnkuendigung } from '@/lib/api/dienst-ankuendigungen'
import { DienstAnkuendigungHinweis, gezeigtSchluessel } from '@/components/personal/DienstAnkuendigungHinweis'

let liste: Benachrichtigung[] = []
const refetch = vi.fn()
vi.mock('@/lib/api/betrieb', () => ({ useBenachrichtigungen: () => ({ data: liste, refetch }) }))

let rollen: string[] = []
vi.mock('@/hooks/useAuth', () => ({ useAuth: () => ({ user: { sub: 'nutzer-1', roles: rollen, scopes: [] } }) }))

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('@/lib/api-client', () => ({ apiClient: api }))
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
vi.mock('sonner', () => ({ toast }))

const kurz = (teil: Partial<Benachrichtigung>): Benachrichtigung => ({
  id: 'a1', titel: 'Beitragsbemessungsgrenze KV/PV', nachricht: '', typ: 'info',
  zeitstempel: '2027-01-01T00:00:00Z', gelesen: false, ...teil,
})
const voll: DienstAnkuendigung = {
  id: 'a1', titel: 'Beitragsbemessungsgrenze KV/PV', text: '', wert_alt: 5812.5, wert_neu: 6375, einheit: 'EUR/Monat',
  gueltig_ab: '2027-01-01', anwendbar_ab_periode: '2027-01-01', rueckwirkend: true,
  rueckrechnung_grundlage: '§ 41c Abs. 1 EStG', quelle_fundstelle: 'SVRGV 2027', veroeffentlicht_am: '2027-01-01T00:00:00Z',
  stand: 'offen',
}

function zeige(pfad = '/dashboard') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[pfad]}>
        <DienstAnkuendigungHinweis />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('DienstAnkuendigungHinweis', () => {
  beforeEach(() => {
    liste = []
    rollen = []
    sessionStorage.clear()
    vi.clearAllMocks()
    api.get.mockResolvedValue({ data: [voll] })
  })

  it('zeigt nichts ohne offene Ankuendigung (Rollen ohne Bezug erhalten vom Server eine leere Liste)', () => {
    liste = [kurz({ gelesen: true })]
    zeige()
    expect(screen.queryByTestId('dienst-ankuendigung-hinweis')).toBeNull()
    expect(screen.queryByTestId('dienst-ankuendigung-dialog')).toBeNull()
  })

  it('zaehlt mehrere, warnt bei Rueckwirkung und verweist auf die Maske', async () => {
    liste = [kurz({}), kurz({ id: 'a2', typ: 'warning' }), kurz({ id: 'a3', gelesen: true })]
    sessionStorage.setItem(gezeigtSchluessel('nutzer-1'), 'x')
    zeige()
    expect(await screen.findByText('2 geänderte Lohnparameter')).toBeTruthy()
    expect(screen.getByText(/rückwirkend/)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Dienstankündigungen öffnen' }).getAttribute('href'))
      .toBe('/personal/dienst-ankuendigungen')
  })

  it('oeffnet beim ersten Aufruf nach der Anmeldung einmal den Dialog mit den Einzelheiten', async () => {
    liste = [kurz({})]
    const { unmount } = zeige()
    const dialog = await screen.findByTestId('dienst-ankuendigung-dialog')
    expect(await within(dialog).findByText(/6\.375 EUR\/Monat/)).toBeTruthy()
    expect(within(dialog).getByText(/§ 41c Abs\. 1 EStG/)).toBeTruthy()
    expect(api.get).toHaveBeenCalledWith('/api/v1/dienst-ankuendigungen?nur_offen=true')
    expect(within(dialog).queryByRole('button', { name: 'Zur Kenntnis nehmen' })).toBeNull()
    unmount()
    zeige()
    expect(await screen.findByTestId('dienst-ankuendigung-hinweis')).toBeTruthy()
    expect(screen.queryByTestId('dienst-ankuendigung-dialog')).toBeNull()
  })

  it('Personal nimmt im Dialog zur Kenntnis - derselbe Serverweg wie die Maske, doppelt klicken zaehlt einmal', async () => {
    liste = [kurz({})]
    rollen = ['PERSONAL_BEARBEITEN']
    let fertig: (wert: unknown) => void = () => undefined
    api.post.mockReturnValue(new Promise((resolve) => { fertig = resolve }))
    zeige()
    const knopf = await screen.findByRole('button', { name: 'Zur Kenntnis nehmen' })
    fireEvent.click(knopf)
    fireEvent.click(knopf)
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/api/v1/dienst-ankuendigungen/a1/kenntnisnahme')
    expect((screen.getByRole('button', { name: 'Wird gespeichert …' }) as HTMLButtonElement).disabled).toBe(true)
    fertig({ data: { ...voll, stand: 'zur_kenntnis_genommen' } })
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Zur Kenntnis genommen: Beitragsbemessungsgrenze KV/PV'))
  })

  it('meldet eine Absage des Servers sichtbar', async () => {
    liste = [kurz({})]
    rollen = ['PERSONAL_ADMIN']
    api.post.mockRejectedValue({ response: { data: { detail: 'Ankuendigung nicht gefunden' } } })
    zeige()
    fireEvent.click(await screen.findByRole('button', { name: 'Zur Kenntnis nehmen' }))
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Ankuendigung nicht gefunden'))
    expect((screen.getByRole('button', { name: 'Zur Kenntnis nehmen' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('schweigt auf der Kenntnisnahme-Maske selbst', () => {
    liste = [kurz({})]
    zeige('/personal/dienst-ankuendigungen')
    expect(screen.queryByTestId('dienst-ankuendigung-hinweis')).toBeNull()
    expect(screen.queryByTestId('dienst-ankuendigung-dialog')).toBeNull()
    expect(sessionStorage.getItem(gezeigtSchluessel('nutzer-1'))).toBeNull()
  })
})
