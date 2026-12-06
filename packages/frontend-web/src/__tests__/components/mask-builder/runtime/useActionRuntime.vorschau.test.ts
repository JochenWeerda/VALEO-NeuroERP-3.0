import { renderHook } from '@testing-library/react'
import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it, vi } from 'vitest'
import { useActionRuntime } from '@/components/mask-builder/runtime/useActionRuntime'
import { apiClient } from '@/lib/api-client'

vi.mock('@/lib/api-client', () => ({ apiClient: { request: vi.fn() } }))

function abgelehnt(code: string): AxiosError {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', config, undefined,
    { status: 409, statusText: 'Conflict', headers: {}, config, data: { code, detail: 'nichts ausgefuehrt' } })
}

describe('ADR-088: Vorschau ohne Vorschauvertrag', () => {
  const action = { key: 'loeschen', label: 'Löschen', dangerLevel: 'critical' as const, method: 'DELETE' as const,
    commandEndpoint: '/api/v1/admin/vordrucke/{entity_id}' }

  it('meldet "keine Vorschau", wenn der Server die Vorschau ablehnt', async () => {
    vi.mocked(apiClient.request).mockReset().mockRejectedValueOnce(abgelehnt('vorschau_nicht_unterstuetzt'))
    const { result } = renderHook(() => useActionRuntime([action], { screenId: 'admin/vordruck-editor', entityId: 'v1', permissions: [] }))
    const antwort = await result.current.executeAction({ actionKey: 'loeschen', mode: 'dryRun' })
    expect(antwort).toMatchObject({ success: false, previewUnsupported: true })
    expect(vi.mocked(apiClient.request).mock.calls[0][0]).toMatchObject({ method: 'DELETE', data: { _mode: 'dryRun' } })
  })

  it('haelt jeden anderen Konflikt und jede abgelehnte Ausfuehrung fuer einen Fehler', async () => {
    const { result } = renderHook(() => useActionRuntime([action], { screenId: 'admin/vordruck-editor', entityId: 'v1', permissions: [] }))
    vi.mocked(apiClient.request).mockReset().mockRejectedValueOnce(abgelehnt('anderer_konflikt'))
    expect((await result.current.executeAction({ actionKey: 'loeschen', mode: 'dryRun' })).previewUnsupported).toBeUndefined()
    vi.mocked(apiClient.request).mockRejectedValueOnce(abgelehnt('vorschau_nicht_unterstuetzt'))
    expect((await result.current.executeAction({ actionKey: 'loeschen', mode: 'execute' })).previewUnsupported).toBeUndefined()
  })
})
