import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { PoiPreview } from '@/components/mask-builder/specialized/poi-preview'

const calls = vi.hoisted(() => ({ error: vi.fn(), source: vi.fn(), remove: vi.fn(), text: vi.fn() }))
vi.mock('maplibre-gl', () => ({
  setWorkerUrl: vi.fn(),
  LngLatBounds: class { extend() {} },
  Map: class {
    addSource = calls.source
    remove = calls.remove
    addLayer() {}
    on(event: string, handler: () => void, click?: (event: unknown) => void) {
      if (event === 'error') calls.error(handler)
      if (event === 'load') handler()
      if (event === 'click') click?.({ features: [{ properties: { index: 0 } }] })
    }
  },
  Popup: class {
    setLngLat() { return this }
    setText(value: string) { calls.text(value); return this }
    addTo() {}
  },
}))
afterEach(cleanup)

it('waits for consent, keeps labels out of the source and removes hidden points', async () => {
  render(<PoiPreview />)
  const folder = (x: number) => `<Folder><name>A</name><Placemark><name>&lt;b&gt;</name><Point><coordinates>${x},53</coordinates></Point></Placemark></Folder>`
  const text = async () => `<kml>${folder(7)}${folder(8)}</kml>`
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'test.kml', size: 500, text }] },
  })
  const load = await screen.findByText('OpenStreetMap laden')
  expect(calls.source).not.toHaveBeenCalled()
  fireEvent.click(load)
  await waitFor(() => expect(calls.source).toHaveBeenCalledTimes(1))
  expect(calls.source.mock.calls[0][1].data.features[0].properties).toEqual({ index: 0 })
  expect(calls.text).toHaveBeenCalledWith('A · <b>')
  fireEvent.click(screen.getAllByRole('checkbox')[0])
  await waitFor(() => expect(calls.source).toHaveBeenCalledTimes(2))
  const features = calls.source.mock.calls[1][1].data.features
  expect(features).toHaveLength(1)
  expect(features[0].geometry.coordinates).toEqual([8, 53])
  fireEvent.click(screen.getByText('Vorschau löschen'))
  expect(calls.remove).toHaveBeenCalledTimes(2)
})

it('retries only on request, preserves the point list and ignores errors from the old map', async () => {
  vi.clearAllMocks()
  render(<PoiPreview />)
  const text = async () => '<kml><Placemark><name>Nord</name><Point><coordinates>7,53</coordinates></Point></Placemark></kml>'
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'test.kml', size: 120, text }] },
  })
  fireEvent.click(await screen.findByText('OpenStreetMap laden'))
  await waitFor(() => expect(calls.error).toHaveBeenCalledTimes(1))
  const oldError = calls.error.mock.calls[0][0]
  act(() => oldError())
  expect(screen.getByRole('alert')).toBeTruthy()
  expect(screen.getByText(/· Nord/)).toBeTruthy()
  expect(calls.remove).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Karte erneut laden' }))
  await waitFor(() => expect(calls.error).toHaveBeenCalledTimes(2))
  expect(calls.remove).toHaveBeenCalledTimes(1)
  act(() => oldError())
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByText(/· Nord/)).toBeTruthy()
  fireEvent.click(screen.getByText('Karte schließen'))
  expect(calls.remove).toHaveBeenCalledTimes(2)
  expect(screen.queryByLabelText('Karte der sichtbaren Punkte')).toBeNull()
})
