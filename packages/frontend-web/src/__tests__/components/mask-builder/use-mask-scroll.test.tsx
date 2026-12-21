import { useRef, type ReactNode } from 'react'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useMaskScroll } from '@/components/mask-builder/runtime/useMaskScroll'
import type { ScrollPolicy } from '@/components/mask-builder/scroll-policy'

/** jsdom misst nichts: Hoehen kommen aus `hoehen`, Beobachter werden von Hand ausgeloest. */
let hoehen: { maske: number; ziel: number }
let resize: (() => void) | undefined

const policy = (teil: Partial<ScrollPolicy>): ScrollPolicy => ({
  verticalOwner: 'table', preventNestedScroll: true, fallback: 'page',
  horizontalScroll: 'tableOnly', preserveScrollPosition: true, stickyTableHeader: true, ...teil,
})
const rect = (top: number, height: number) => ({ top, height, bottom: top + height, left: 0, width: 100, right: 100, x: 0, y: top, toJSON: () => ({}) }) as DOMRect

function Maske({ regel, children }: { regel?: ScrollPolicy; children?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  useMaskScroll(ref, 'test/maske', regel)
  return <div ref={ref} data-testid="maske" data-screen-definition="test/maske">{children}</div>
}
const Tabelle = ({ name }: { name: string }) => (
  <div data-scroll-table={name}><div data-scroll-body="" data-testid={`rumpf-${name}`} /></div>
)
const Register = ({ aktiv }: { aktiv: string }) => <>{['a', 'b'].map(key => (
  <div key={key} data-scroll-tab={key} data-testid={`tab-${key}`} data-state={key === aktiv ? 'active' : 'inactive'} />
))}</>

beforeEach(() => {
  hoehen = { maske: 300, ziel: 200 }
  resize = undefined
  vi.stubGlobal('innerHeight', 900)
  vi.stubGlobal('innerWidth', 1200)
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { cb(0); return 1 })
  vi.stubGlobal('cancelAnimationFrame', () => undefined)
  vi.stubGlobal('ResizeObserver', class {
    constructor(cb: () => void) { resize = cb }
    observe() { /* Beobachtung wird von Hand ausgeloest */ }
    disconnect() { resize = undefined }
  })
  vi.spyOn(HTMLElement.prototype, 'getClientRects').mockReturnValue([rect(0, 10)] as unknown as DOMRectList)
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(() => hoehen.ziel)
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return this.dataset.testid === 'maske' ? rect(0, hoehen.maske) : rect(0, 900)
  })
})
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

describe('useMaskScroll', () => {
  it('gibt genau der benannten Tabelle den Scrollbereich und den freien Platz', () => {
    const { getByTestId } = render(<Maske regel={policy({ ownerKey: 'zwei' })}><Tabelle name="eins" /><Tabelle name="zwei" /></Maske>)
    expect(getByTestId('rumpf-eins').dataset.verticalOwner).toBeUndefined()
    expect(getByTestId('rumpf-zwei').dataset.verticalOwner).toBe('true')
    // 900 Fenster - 300 Maske + 200 Tabelle - 24 Abstand
    expect(getByTestId('rumpf-zwei').style.getPropertyValue('--mask-room')).toBe('776px')
    expect(getByTestId('maske').dataset).toMatchObject({ maskScroll: 'table', horizontalScroll: 'tableOnly', stickyTableHeader: 'true' })
  })

  it('nimmt ohne Schluessel die erste Tabelle und sonst den Inhaltsbereich', () => {
    const tabelle = render(<Maske regel={policy({})}><Tabelle name="eins" /><Tabelle name="zwei" /></Maske>)
    expect(tabelle.getByTestId('rumpf-eins').dataset.verticalOwner).toBe('true')
    tabelle.unmount()
    const inhalt = render(<Maske regel={policy({ verticalOwner: 'content' })}><div data-scroll-content="" data-testid="inhalt" /></Maske>)
    expect(inhalt.getByTestId('inhalt').dataset.verticalOwner).toBe('true')
  })

  it('faellt bei zu wenig Platz auf die Seite zurueck und raeumt den Bereich auf', () => {
    const { getByTestId } = render(<Maske regel={policy({})}><Tabelle name="eins" /></Maske>)
    hoehen.maske = 1000
    act(() => resize?.())
    expect(getByTestId('maske').dataset.maskScroll).toBe('page')
    expect(getByTestId('rumpf-eins').dataset.verticalOwner).toBeUndefined()
    expect(getByTestId('rumpf-eins').style.getPropertyValue('--mask-room')).toBe('')
  })

  it.each([['schmales Fenster', () => vi.stubGlobal('innerWidth', 390)], ['Seitenregel', () => undefined]])(
    'scrollt die Seite: %s', (fall, vorbereiten) => {
      vorbereiten()
      const { getByTestId } = render(<Maske regel={policy({ verticalOwner: fall === 'Seitenregel' ? 'page' : 'table' })}><Tabelle name="eins" /></Maske>)
      expect(getByTestId('maske').dataset.maskScroll).toBe('page')
      expect(getByTestId('rumpf-eins').dataset.verticalOwner).toBeUndefined()
    })

  it('oeffnet im Dialog und in einer Maske in der Maske keinen zweiten Bereich', () => {
    const dialog = render(<div role="dialog"><Maske regel={policy({})}><Tabelle name="eins" /></Maske></div>)
    expect(dialog.getByTestId('maske').dataset.maskScroll).toBe('dialog')
    expect(dialog.getByTestId('rumpf-eins').dataset.verticalOwner).toBeUndefined()
    dialog.unmount()
    const innen = render(<div data-mask-scroll="table"><Maske regel={policy({})}><Tabelle name="eins" /></Maske></div>)
    expect(innen.getByTestId('maske').dataset.maskScroll).toBe('page')
  })

  it('rechnet innerhalb eines scrollenden Rahmens mit dessen Hoehe', () => {
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600)
    const { getByTestId } = render(<div style={{ overflowY: 'auto' }}><Maske regel={policy({})}><Tabelle name="eins" /></Maske></div>)
    expect(getByTestId('rumpf-eins').style.getPropertyValue('--mask-room')).toBe('476px')
  })

  it.each([[true, 120], [false, 0]])('Registerwechsel mit preserveScrollPosition=%s stellt %i wieder her', (merken, erwartet) => {
    const regel = policy({ verticalOwner: 'activeTab', preserveScrollPosition: merken })
    const { getByTestId, rerender } = render(<Maske regel={regel}><Register aktiv="a" /></Maske>)
    getByTestId('tab-a').scrollTop = 120
    fireEvent.scroll(getByTestId('tab-a'))
    rerender(<Maske regel={regel}><Register aktiv="b" /></Maske>)
    act(() => resize?.())
    expect(getByTestId('tab-a').dataset.verticalOwner).toBeUndefined()
    expect(getByTestId('tab-b').dataset.verticalOwner).toBe('true')
    getByTestId('tab-a').scrollTop = 0
    rerender(<Maske regel={regel}><Register aktiv="a" /></Maske>)
    act(() => resize?.())
    expect(getByTestId('tab-a').scrollTop).toBe(erwartet)
  })

  it('holt ein verdecktes Feld beim Fokus ins Bild, ein sichtbares nicht', () => {
    const scrollIntoView = vi.fn()
    const treffer = vi.fn<() => Element | null>()
    const { getByTestId } = render(<Maske regel={policy({})}><input data-testid="feld" /><Tabelle name="eins" /></Maske>)
    getByTestId('feld').scrollIntoView = scrollIntoView
    Object.defineProperty(document, 'elementFromPoint', { value: treffer, configurable: true })
    treffer.mockReturnValue(getByTestId('feld'))
    fireEvent.focusIn(getByTestId('feld'))
    expect(scrollIntoView).not.toHaveBeenCalled()
    treffer.mockReturnValue(getByTestId('maske'))
    fireEvent.focusIn(getByTestId('feld'))
    expect(scrollIntoView).toHaveBeenCalledWith({ block: 'center', inline: 'nearest' })
    Reflect.deleteProperty(document, 'elementFromPoint')
  })

  it('entfernt beim Abbau alle Markierungen und tut ohne Regel nichts', () => {
    const { getByTestId, rerender } = render(<Maske regel={policy({})}><Tabelle name="eins" /></Maske>)
    rerender(<Maske><Tabelle name="eins" /></Maske>)
    expect(getByTestId('maske').dataset.maskScroll).toBeUndefined()
    expect(getByTestId('maske').dataset.stickyTableHeader).toBeUndefined()
    expect(getByTestId('rumpf-eins').dataset.verticalOwner).toBeUndefined()
    expect(resize).toBeUndefined()
  })
})
