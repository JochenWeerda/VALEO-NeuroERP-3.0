import { cleanup, fireEvent, render, screen, act } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { PoiPreview } from '@/components/mask-builder/specialized/poi-preview'

afterEach(cleanup)
function select(text: () => Promise<string>, size = 100) {
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'test.KML', size, text }] },
  })
}
const point = '<Placemark><name>&lt;img src=x&gt;</name><Point><coordinates>7,53</coordinates></Point></Placemark>'
const folder = `<Folder><name>A</name>${point}</Folder>`

it('isolates duplicate layers, counts invalid points and renders markup as text', async () => {
  const { container } = render(<PoiPreview />)
  select(async () => `<kml>${folder}${folder}<Placemark/></kml>`)
  await screen.findByText('2 gültig · 1 verworfen · 2 sichtbar')
  fireEvent.click(screen.getAllByRole('checkbox')[0])
  expect(screen.getByRole('status').textContent).toContain('1 sichtbar')
  expect(screen.getByText('A · <img src=x>')).toBeTruthy()
  expect(container.querySelector('img')).toBeNull()
})

it('limits rendered points and returns to the first page after filtering', async () => {
  render(<PoiPreview />)
  select(async () => `<kml><Folder>${point.repeat(20)}</Folder>${folder}</kml>`)
  fireEvent.click(await screen.findByText('Weiter'))
  expect(screen.getByText('A · <img src=x>')).toBeTruthy()
  fireEvent.click(screen.getAllByRole('checkbox')[1])
  expect(screen.getAllByText(/· <img/)).toHaveLength(20)
})

it('rejects oversized files before reading', () => {
  render(<PoiPreview />)
  const read = vi.fn()
  select(read, 20_000_001)
  expect(read).not.toHaveBeenCalled()
  expect(screen.getByRole('status').textContent).toContain('20 MB')
})

it('does not restore discarded data after a slow read', async () => {
  render(<PoiPreview />)
  let finish!: (value: string) => void
  select(() => new Promise(resolve => { finish = resolve }))
  fireEvent.click(screen.getByText('Vorschau löschen'))
  await act(async () => finish(`<kml>${folder}</kml>`))
  expect(screen.queryByRole('checkbox')).toBeNull()
})

it('renders GeoJSON without failing on deeply nested attributes', async () => {
  render(<PoiPreview />)
  const nested = `${'['.repeat(15000)  }0${  ']'.repeat(15000)}`
  const text = async () => `{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"name":"Test","data":${nested}},"geometry":{"type":"Point","coordinates":[7,53]}}]}`
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'test.geojson', size: 30100, text }] },
  })
  expect(await screen.findByText(/· Test/)).toBeTruthy()
})

it('does not parse a pending file after the preview is closed', async () => {
  const { unmount } = render(<PoiPreview />)
  let finish!: (value: string) => void
  const pending = new Promise<string>(resolve => { finish = resolve })
  select(() => pending)
  unmount()
  const parse = vi.spyOn(DOMParser.prototype, 'parseFromString')
  try {
    await act(async () => finish(`<kml>${folder}</kml>`))
    expect(parse).not.toHaveBeenCalled()
  } finally {
    parse.mockRestore()
  }
})

it('hides all layers, allows an isolated selection and restores page one', async () => {
  const { container } = render(<PoiPreview />)
  select(async () => `<kml>${folder.repeat(21)}</kml>`)
  fireEvent.click(await screen.findByText('Weiter'))
  fireEvent.click(screen.getByText('Alle Ebenen ausblenden'))
  expect(screen.getByRole('status').textContent).toContain('· 0 sichtbar')
  expect(container.querySelector('details')).toBeNull()
  expect(screen.getByText('Alle Ebenen ausblenden').hasAttribute('disabled')).toBe(true)
  fireEvent.click(screen.getAllByRole('checkbox')[20])
  expect(container.querySelectorAll('details')).toHaveLength(1)
  fireEvent.click(screen.getByText('Alle Ebenen einblenden'))
  expect(screen.getByText('Seite 1 von 2')).toBeTruthy()
  expect(container.querySelectorAll('details')).toHaveLength(20)
  expect(screen.getByText('Alle Ebenen einblenden').hasAttribute('disabled')).toBe(true)
})

it('reports KML positions in file order and clears diagnostics with the preview', async () => {
  render(<PoiPreview />)
  select(async () => `<kml>${folder}<Placemark/>${point.replace('7,53', '7,91')}</kml>`)
  await screen.findByText('Eintrag 2 – Genau ein Punkt erforderlich')
  expect(screen.getByText('Eintrag 3 – Ungültige Koordinaten')).toBeTruthy()
  fireEvent.click(screen.getByText('Vorschau löschen'))
  expect(screen.queryByLabelText('Verworfene Einträge')).toBeNull()
})

it('bounds GeoJSON diagnostics and omits rejected source values', async () => {
  render(<PoiPreview />)
  const text = async () => JSON.stringify({
    type: 'FeatureCollection', features: Array(12).fill({ name: 'Nicht anzeigen' }),
  })
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'test.geojson', size: 500, text }] },
  })
  await screen.findByText('Weitere verworfene Einträge: 2')
  expect(screen.getAllByText(/Ungültiger GeoJSON-Eintrag/)).toHaveLength(10)
  expect(screen.queryByText(/Nicht anzeigen/)).toBeNull()
})

it('clears stale layers, explains incompatible CRS and accepts a corrected file with the same name', async () => {
  render(<PoiPreview />)
  const input = screen.getByLabelText('Kartendatei auswählen')
  const upload = (crs?: unknown) => {
    const features = [{ type: 'Feature', geometry: { type: 'Point', coordinates: [7, 53] }, properties: { layer: 'Nord' } }]
    const text = async () => JSON.stringify({ type: 'FeatureCollection', features, crs })
    fireEvent.change(input, { target: { files: [{ name: 'test.geojson', size: 200, text }] } })
  }
  upload()
  await screen.findByText('1 gültig · 0 verworfen · 1 sichtbar')
  upload({ type: 'name', properties: { name: 'EPSG:3857' } })
  await screen.findByText(/WGS 84/)
  expect(screen.queryByRole('checkbox')).toBeNull()
  expect(screen.queryByText('OpenStreetMap laden')).toBeNull()
  upload()
  await screen.findByText('1 gültig · 0 verworfen · 1 sichtbar')
  expect(screen.queryByText(/WGS 84/)).toBeNull()
})

it('requires fresh map consent when replacing a file with the same name', async () => {
  render(<PoiPreview />)
  const read = async () => `<kml>${folder}</kml>`
  select(read)
  fireEvent.click(await screen.findByText('OpenStreetMap laden'))
  const previous = screen.getByLabelText('Karte der sichtbaren Punkte')
  await act(async () => { select(read) })
  expect(previous.isConnected).toBe(false)
  expect(screen.queryByLabelText('Karte der sichtbaren Punkte')).toBeNull()
  expect(screen.getByText('OpenStreetMap laden')).toBeTruthy()
})
