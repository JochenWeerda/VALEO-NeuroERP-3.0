import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TourAendernDialog, verschiebe } from '@/pages/logistik/tour-aendern-dialog'

const api = vi.hoisted(() => ({
  fetchTourWithDeliveryHints: vi.fn(),
  patchLogisticsTour: vi.fn(),
}))
vi.mock('@/lib/api/logistics-tours', () => api)
const toast = vi.fn()
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast }) }))

function zeige(onClose = vi.fn()) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <TourAendernDialog
        tourId="T-1"
        fahrzeuge={[{ value: 'F-1', label: 'LER-AB 1' }, { value: 'F-2', label: 'LER-AB 2' }]}
        fahrer={[{ value: 'DR-1', label: 'Hinrich Janssen' }]}
        onClose={onClose}
      />
    </QueryClientProvider>,
  )
  return onClose
}

describe('Tour aendern (LO-03)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.fetchTourWithDeliveryHints.mockResolvedValue({
      id: 'T-1', date: '2026-12-28T06:00:00+00:00', vehicle_id: 'F-1', driver_id: null, notes: '',
      stops: [
        { id: 'S-1', status: 'ABGELIEFERT', address: 'Hof Meyer' },
        { id: 'S-2', status: 'GEPLANT', address: 'Muehle Leer' },
        { id: 'S-3', status: 'GEPLANT', address: 'Lager Aurich' },
      ],
    })
    api.patchLogisticsTour.mockResolvedValue({ id: 'T-1' })
  })

  it('verschiebt nur innerhalb der Grenzen', () => {
    expect(verschiebe(['a', 'b', 'c'], 2, -1)).toEqual(['a', 'c', 'b'])
    expect(verschiebe(['a', 'b'], 0, -1)).toEqual(['a', 'b'])
  })

  it('schickt Fahrzeug, Fahrer und die neue Folge der offenen Stopps', async () => {
    const onClose = zeige()
    await screen.findByText('Muehle Leer')
    expect(screen.getByText(/Hof Meyer/)).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Fahrzeug'), { target: { value: 'F-2' } })
    fireEvent.change(screen.getByLabelText('Fahrer'), { target: { value: 'DR-1' } })
    fireEvent.click(screen.getAllByLabelText('Stopp nach unten')[0])
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(api.patchLogisticsTour).toHaveBeenCalledTimes(1))
    const [tourId, body] = api.patchLogisticsTour.mock.calls[0]
    expect(tourId).toBe('T-1')
    expect(body).toMatchObject({ vehicle_id: 'F-2', driver_id: 'DR-1', stopp_reihenfolge: ['S-3', 'S-2'] })
    await waitFor(() => expect(onClose).toHaveBeenCalled())
  })

  it('meldet einen abgewiesenen Fuhrpark und bleibt offen', async () => {
    api.patchLogisticsTour.mockRejectedValue(new Error('Fahrzeug steht nicht im Fuhrpark'))
    const onClose = zeige()
    await screen.findByText('Muehle Leer')
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(toast).toHaveBeenCalledWith(expect.objectContaining({ variant: 'destructive' })))
    expect(onClose).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Speichern' })).not.toBeDisabled()
  })
})
