import { renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { useActionRuntime } from '@/components/mask-builder/runtime/useActionRuntime'
import { apiClient } from '@/lib/api-client'

vi.mock('@/lib/api-client', () => ({ apiClient: { request: vi.fn() } }))

// Zeilenaktion der Kundenakte (Register Erklaerungen): der Fachweg antwortet mit dem Datensatz, ohne Umschlag.
const aktion = { key: 'erklaerung_eingang_bestaetigung', label: 'Eingang erfassen', dangerLevel: 'moderate' as const,
  method: 'POST' as const, commandEndpoint: '/api/v1/crm/kundenerklaerungen/{entity_id}/actions/eingang-erfassen' }
const opts = { screenId: 'crm/customer-360', entityId: 'kunde-1', permissions: [] }

describe('Zeilenaktion auf einen Fachweg ohne Ergebnisumschlag', () => {
  it('gilt bei 2xx als Erfolg und ruft die Zeile auf', async () => {
    vi.mocked(apiClient.request).mockReset().mockResolvedValueOnce({ data: { id: 'e-1', stand: 'gueltig' }, status: 201 } as never)
    const { result } = renderHook(() => useActionRuntime([aktion], opts))
    const antwort = await result.current.executeAction({ actionKey: aktion.key, entityId: 'kunde-1~sortenschutz', mode: 'execute' })
    expect(antwort).toMatchObject({ success: true, actionKey: aktion.key })
    expect(vi.mocked(apiClient.request).mock.calls[0][0].url)
      .toBe('/api/v1/crm/kundenerklaerungen/kunde-1~sortenschutz/actions/eingang-erfassen')
  })

  it('bleibt eine Ablehnung, wenn der Weg success=false meldet', async () => {
    vi.mocked(apiClient.request).mockReset().mockResolvedValueOnce({ data: { success: false, error: 'gesperrt' } } as never)
    const { result } = renderHook(() => useActionRuntime([aktion], opts))
    expect(await result.current.executeAction({ actionKey: aktion.key, entityId: 'kunde-1~x', mode: 'execute' }))
      .toMatchObject({ success: false, error: 'gesperrt' })
  })

  it('zaehlt einen Trockenlauf nie als Erfolg', async () => {
    vi.mocked(apiClient.request).mockReset().mockResolvedValueOnce({ data: { id: 'e-1' } } as never)
    const { result } = renderHook(() => useActionRuntime([aktion], opts))
    expect((await result.current.executeAction({ actionKey: aktion.key, entityId: 'kunde-1~x', mode: 'dryRun' })).success).toBeFalsy()
  })

  it('aendert nichts an Seitenaktionen: deren Antwort bleibt das Ergebnis', async () => {
    vi.mocked(apiClient.request).mockReset().mockResolvedValueOnce({ data: { id: 'kunde-1' } } as never)
    const { result } = renderHook(() => useActionRuntime([aktion], opts))
    expect((await result.current.executeAction({ actionKey: aktion.key, mode: 'execute' })).success).toBeFalsy()
  })
})
