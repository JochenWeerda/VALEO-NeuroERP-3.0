import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { PoiPreview } from '@/components/mask-builder/specialized/poi-preview'

afterEach(cleanup)

it('keeps clear inactive until there is something to clear and resets error state', async () => {
  render(<PoiPreview />)
  const clear = screen.getByRole('button', { name: 'Vorschau löschen' }) as HTMLButtonElement
  expect(clear.disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'punkte.kml.exe', size: 12 }] },
  })
  await screen.findByText('Bitte KML oder GeoJSON auswählen.')
  expect(clear.disabled).toBe(false)
  fireEvent.click(clear)
  expect(clear.disabled).toBe(true)
  expect(screen.getByRole('status').textContent).toContain('bleibt lokal')
})

it('offers keyboard accessible controls without submitting the surrounding form', async () => {
  render(<form><PoiPreview /></form>)
  const point = '<Placemark><Point><coordinates>7,53</coordinates></Point></Placemark>'
  const text = async () => '<kml><Folder>' + point.repeat(21) + '</Folder><Folder/></kml>'
  fireEvent.change(screen.getByLabelText('Kartendatei auswählen'), {
    target: { files: [{ name: 'punkte.kml', size: 2000, text }] },
  })
  const next = await screen.findByRole('button', { name: 'Weiter' })
  next.focus()
  expect(document.activeElement).toBe(next)
  for (const button of screen.getAllByRole('button')) expect(button.getAttribute('type')).toBe('button')
  fireEvent.click(next)
  expect(screen.getByText('Seite 2 von 2')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Alle Ebenen ausblenden' }))
  expect(screen.queryByRole('navigation')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Alle Ebenen einblenden' }))
  expect(screen.getByText('Seite 1 von 2')).toBeTruthy()
})
