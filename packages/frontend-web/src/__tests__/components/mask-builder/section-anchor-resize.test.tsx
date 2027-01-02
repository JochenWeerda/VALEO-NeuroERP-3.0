import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { SectionPageRenderer } from '@/components/mask-builder/renderers/SectionPageRenderer'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function mountStrip() {
  const sections = ['a', 'b', 'c'].map(key => ({ key, label: key, lazy: false, render: () => null }))
  const view = render(<SectionPageRenderer header={() => null} sections={sections} />)
  const list = screen.getByTestId('section-anchor-nav').querySelector('ul')!
  const link = list.querySelector('a[aria-current="location"]')!
  vi.spyOn(list, 'getBoundingClientRect').mockReturnValue(new DOMRect(10, 0, 100, 44))
  const rect = vi.spyOn(link, 'getBoundingClientRect')
  return { list, rect, unmount: view.unmount }
}

it('keeps the active anchor visible on resize and disconnects on unmount', () => {
  const callbacks = new Map<Element, () => void>()
  vi.stubGlobal('ResizeObserver', class {
    private targets = new Set<Element>()
    constructor(private callback: () => void) {}
    observe(target: Element) {
      this.targets.add(target)
      callbacks.set(target, this.callback)
    }
    disconnect() {
      this.targets.forEach(target => callbacks.delete(target))
    }
  })
  const { list, rect, unmount } = mountStrip()
  const resize = callbacks.get(list)!
  rect.mockReturnValue(new DOMRect(95, 0, 55, 44))
  resize()
  expect(list.scrollLeft).toBe(40)
  rect.mockReturnValue(new DOMRect(20, 0, 55, 44))
  resize()
  expect(list.scrollLeft).toBe(40)
  rect.mockReturnValue(new DOMRect(-10, 0, 55, 44))
  resize()
  expect(list.scrollLeft).toBe(20)
  rect.mockReturnValue(new DOMRect(30, 0, 180, 44))
  resize()
  expect(list.scrollLeft).toBe(40)
  unmount()
  expect(callbacks.has(list)).toBe(false)
})

it('removes the window fallback when ResizeObserver is unavailable', () => {
  vi.stubGlobal('ResizeObserver', undefined)
  const { list, rect, unmount } = mountStrip()
  rect.mockReturnValue(new DOMRect(105, 0, 25, 44))
  window.dispatchEvent(new Event('resize'))
  expect(list.scrollLeft).toBe(20)
  unmount()
  window.dispatchEvent(new Event('resize'))
  expect(list.scrollLeft).toBe(20)
})

it('keeps the target selected after fractional scroll rounding', async () => {
  mountStrip()
  vi.spyOn(window, 'scrollY', 'get').mockReturnValue(200)
  vi.spyOn(document.documentElement, 'scrollHeight', 'get').mockReturnValue(5000)
  vi.spyOn(screen.getByTestId('section-page-sticky'), 'getBoundingClientRect')
    .mockReturnValue(new DOMRect(0, 0, 320, 42))
  const regions = screen.getAllByRole('region')
  vi.spyOn(regions[1], 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 58.40625, 320, 50))
  vi.spyOn(regions[2], 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 59, 320, 50))
  await act(async () => {
    window.dispatchEvent(new Event('scroll'))
    await new Promise<void>(resolve => window.requestAnimationFrame(() => resolve()))
  })
  expect(screen.getByTestId('section-anchor-b').getAttribute('aria-current')).toBe('location')
})
