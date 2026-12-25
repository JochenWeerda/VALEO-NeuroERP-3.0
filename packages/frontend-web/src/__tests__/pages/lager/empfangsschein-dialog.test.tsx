import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const post = vi.fn()
const toast = vi.fn()
const invalidateQueries = vi.fn()

vi.mock('@tanstack/react-query', () => ({ useQueryClient: () => ({ invalidateQueries }) }))
vi.mock('@/hooks/use-toast', () => ({ useToast: () => ({ toast }) }))
vi.mock('@/lib/api-client', () => ({
  apiClient: { post: (...args: unknown[]) => post(...args) },
  getAxiosErrorMessage: (e: unknown) => String((e as Error).message),
}))
vi.mock('@/lib/api/inventory', () => ({
  useWarehouses: () => ({ data: { items: [{ id: 'wh-3', code: 'HALLE-3', name: 'Halle 3' }] } }),
}))

import { EmpfangsscheinDialog, empfangsscheinRumpf } from '@/pages/lager/empfangsschein-dialog'

const basis = {
  einlagerungs_nr: '', eigentuemer_id: 'K-4711', eigentuemer_name: '', warehouse_id: 'wh-3', lagerort: '',
  artikel_nr: 'RAPS-1', charge: '', menge_eingelagert: '24,5', einlagerungsdatum: '2026-12-25',
  geplante_auslagerung: '', notiz: '',
}

describe('empfangsscheinRumpf', () => {
  it('nennt fehlende Pflichtangaben statt zu speichern', () => {
    expect(empfangsscheinRumpf({ ...basis, eigentuemer_id: ' ' })).toBe('Eigentümer fehlt')
    expect(empfangsscheinRumpf({ ...basis, warehouse_id: '' })).toBe('Lagerhalle fehlt')
    expect(empfangsscheinRumpf({ ...basis, menge_eingelagert: '0' })).toBe('Menge muss größer als 0 sein')
  })

  it('liest die Menge mit Dezimalkomma und laesst leere Felder weg', () => {
    expect(empfangsscheinRumpf(basis)).toMatchObject({
      eigentuemer_id: 'K-4711', warehouse_id: 'wh-3', artikel_nr: 'RAPS-1', menge_eingelagert: 24.5,
      einlagerungs_nr: null, charge: null,
    })
  })
})

describe('EmpfangsscheinDialog', () => {
  beforeEach(() => { post.mockReset(); toast.mockReset(); invalidateQueries.mockReset() })

  it('speichert einmal, laedt die Maske neu und meldet die Nummer', async () => {
    let fertig: (v: unknown) => void = () => undefined
    post.mockReturnValue(new Promise((r) => { fertig = r }))
    const onClose = vi.fn()
    render(<EmpfangsscheinDialog open screenId="lager/fremdware" onClose={onClose} />)
    fireEvent.change(screen.getByLabelText('Lagerhalle'), { target: { value: 'wh-3' } })
    fireEvent.change(screen.getByLabelText('Eigentümer (Kundennummer)'), { target: { value: 'K-4711' } })
    fireEvent.change(screen.getByLabelText('Menge'), { target: { value: '12' } })
    const knopf = screen.getByRole('button', { name: 'Empfangsschein speichern' })
    fireEvent.click(knopf)
    fireEvent.click(knopf)
    expect(post).toHaveBeenCalledTimes(1)
    expect(post.mock.calls[0][0]).toBe('/api/v1/einkauf/fremdwaren-einlagerung')
    fertig({ data: { id: 'x', einlagerungs_nr: 'ES-20261225-001' } })
    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(invalidateQueries).toHaveBeenCalledWith({ queryKey: ['lager/fremdware'] })
    expect(toast).toHaveBeenCalledWith(expect.objectContaining({ description: 'ES-20261225-001' }))
  })

  it('zeigt den Serverfehler und bleibt offen', async () => {
    post.mockRejectedValue(new Error('Empfangsschein ES-1 gibt es schon'))
    const onClose = vi.fn()
    render(<EmpfangsscheinDialog open screenId="lager/fremdware" onClose={onClose} />)
    fireEvent.change(screen.getByLabelText('Lagerhalle'), { target: { value: 'wh-3' } })
    fireEvent.change(screen.getByLabelText('Eigentümer (Kundennummer)'), { target: { value: 'K-1' } })
    fireEvent.change(screen.getByLabelText('Menge'), { target: { value: '3' } })
    fireEvent.click(screen.getByRole('button', { name: 'Empfangsschein speichern' }))
    await waitFor(() => expect(toast).toHaveBeenCalledWith(expect.objectContaining({ variant: 'destructive' })))
    expect(onClose).not.toHaveBeenCalled()
  })
})
