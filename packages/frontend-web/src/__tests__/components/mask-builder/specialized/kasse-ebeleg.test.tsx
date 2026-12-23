/** ADR-FIN-CASH-001 BON-02: E-Beleg nur mit angehakter Zustimmung, einmal je Klick, mit sichtbarem Ergebnis. */
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { EbelegSenden } from '@/components/mask-builder/specialized/pos/ebeleg'
import { posApi } from '@/components/mask-builder/specialized/pos/pos-api'

const { meldung } = vi.hoisted(() => ({ meldung: { error: vi.fn(), success: vi.fn(), info: vi.fn(), warning: vi.fn() } }))
vi.mock('sonner', () => ({ toast: meldung }))

const ergebnis = { bon_id: 'b1', belegnummer: 'POS-1', empfaenger: 'kunde@example.invalid', zustimmung_am: '', versendet: [] }

const oeffnen = () => {
  render(<EbelegSenden bonId="b1" />)
  fireEvent.click(screen.getByRole('button', { name: /E-Beleg senden/ }))
  fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/), { target: { value: ' kunde@example.invalid ' } })
}

beforeEach(() => { vi.restoreAllMocks(); vi.clearAllMocks() })

describe('E-Beleg', () => {
  it('ohne Zustimmung lässt sich nicht senden', () => {
    const senden = vi.spyOn(posApi, 'ebeleg')
    oeffnen()
    expect(screen.getByRole('button', { name: 'Senden' })).toBeDisabled()
    fireEvent.submit(screen.getByRole('form', { name: 'E-Beleg senden' }))
    expect(senden).not.toHaveBeenCalled()
  })

  it('mit Zustimmung sendet einmal und meldet den Erfolg', async () => {
    let fertig: (_e: typeof ergebnis) => void = () => undefined
    const senden = vi.spyOn(posApi, 'ebeleg').mockImplementation(() => new Promise((r) => { fertig = r }))
    oeffnen()
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: 'Senden' }))
    expect(screen.getByRole('button', { name: 'Sendet…' })).toBeDisabled()
    fireEvent.submit(screen.getByRole('form', { name: 'E-Beleg senden' })) // Doppelklick
    fertig(ergebnis)
    await waitFor(() => expect(meldung.success).toHaveBeenCalledWith(expect.stringContaining('kunde@example.invalid')))
    expect(senden).toHaveBeenCalledTimes(1)
    expect(senden).toHaveBeenCalledWith('b1', 'kunde@example.invalid', true)
  })

  it('ein gescheiterter Versand wird gemeldet und das Formular bleibt offen', async () => {
    vi.spyOn(posApi, 'ebeleg').mockRejectedValue(new Error('kein Postfach'))
    oeffnen()
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: 'Senden' }))
    await waitFor(() => expect(meldung.error).toHaveBeenCalledWith(expect.stringContaining('kein Postfach')))
    expect(screen.getByRole('button', { name: 'Senden' })).toBeEnabled()
  })
})
