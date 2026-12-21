import { useLayoutEffect, type RefObject } from 'react'
import type { ScrollPolicy } from '../scroll-policy'
import './mask-scroll.css'

export function useMaskScroll(ref: RefObject<HTMLElement | null>, id: string, policy?: ScrollPolicy) {
  const { verticalOwner, ownerKey, preserveScrollPosition, horizontalScroll, stickyTableHeader } = policy ?? {}
  useLayoutEffect(() => {
    const root = ref.current
    if (!root || !verticalOwner || typeof ResizeObserver === 'undefined') return
    const dialog = root.closest<HTMLElement>('[role="dialog"],dialog')
    let parent = root.parentElement
    while (parent && !/auto|scroll/.test(getComputedStyle(parent).overflowY)) parent = parent.parentElement
    const page = parent ?? document.documentElement
    const positions = new Map<string, number>()
    let current: HTMLElement | undefined
    let frame = 0
    const visible = (selector: string) => Array.from(root.querySelectorAll<HTMLElement>(selector))
      .filter(el => el.closest('[data-screen-definition]') === root && el.getClientRects().length)
    const update = () => {
      const target = verticalOwner === 'table'
        ? visible('[data-scroll-body]').find(el => !ownerKey || el.closest<HTMLElement>('[data-scroll-table]')?.dataset.scrollTable === ownerKey)
        : verticalOwner === 'activeTab' ? visible('[data-scroll-tab][data-state="active"]')[0]
          : verticalOwner === 'content' ? visible('[data-scroll-content]')[0] : undefined
      const rect = root.getBoundingClientRect()
      const port = page.getBoundingClientRect()
      const bottom = Math.min(innerHeight, parent ? port.top + parent.clientHeight : innerHeight)
      const space = Math.floor(bottom - Math.max(0, rect.top, parent ? port.top : 0) - rect.height + (target?.offsetHeight ?? 0) - 24)
      const next = !dialog && !root.parentElement?.closest("[data-mask-scroll]") && innerWidth >= 768 && space >= 160 ? target : undefined
      const changed = current !== next
      if (changed) {
        if (current) {
          delete current.dataset.verticalOwner
          current.style.removeProperty('--mask-room')
        }
        current = next
        if (next) next.dataset.verticalOwner = 'true'
      }
      root.dataset.maskScroll = dialog ? 'dialog' : next ? verticalOwner : 'page'
      if (next) {
        next.style.setProperty('--mask-room', `${space  }px`)
        if (changed && next.dataset.scrollTab && positions.has(next.dataset.scrollTab)) {
          next.scrollTop = positions.get(next.dataset.scrollTab) ?? 0
          positions.delete(next.dataset.scrollTab)
        }
      }
    }
    const schedule = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(update)
    }
    const remember = (event: Event) => {
      if (preserveScrollPosition && current && event.target === current && current.dataset.scrollTab) {
        positions.set(current.dataset.scrollTab, current.scrollTop)
      }
    }
    const focus = (event: FocusEvent) => {
      if (!(event.target instanceof HTMLElement) || !document.elementFromPoint) return
      const field = event.target
      const box = field.getBoundingClientRect()
      const bounds = (current?.contains(field) ? current : page).getBoundingClientRect()
      if (box.top < Math.max(0, bounds.top) || box.bottom > Math.min(innerHeight, bounds.bottom)
        || !field.contains(document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2))) {
        field.scrollIntoView?.({ block: 'center', inline: 'nearest' })
      }
    }
    root.dataset.horizontalScroll = horizontalScroll
    root.dataset.stickyTableHeader = String(stickyTableHeader)
    const resize = new ResizeObserver(schedule)
    resize.observe(root)
    resize.observe(page)
    const mutations = new MutationObserver(schedule)
    mutations.observe(root, { subtree: true, childList: true, attributes: true, attributeFilter: ['hidden', 'data-state'] })
    window.addEventListener('resize', schedule)
    root.addEventListener('scroll', remember, true)
    root.addEventListener('focusin', focus)
    update()
    return () => {
      cancelAnimationFrame(frame)
      mutations.disconnect()
      resize.disconnect()
      window.removeEventListener('resize', schedule)
      root.removeEventListener('scroll', remember, true)
      root.removeEventListener('focusin', focus)
      if (current) {
        delete current.dataset.verticalOwner
        current.style.removeProperty('--mask-room')
      }
      delete root.dataset.maskScroll
      delete root.dataset.horizontalScroll
      delete root.dataset.stickyTableHeader
    }
  }, [ref, id, verticalOwner, ownerKey, preserveScrollPosition, horizontalScroll, stickyTableHeader])
}
