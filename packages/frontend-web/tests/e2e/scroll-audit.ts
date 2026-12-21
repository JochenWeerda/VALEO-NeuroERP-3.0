// Self-contained for Playwright locator.evaluate().
export function auditScroll(root: Element): string[] {
  const issues = new Set<string>()
  const modal = root.closest('[role="dialog"],dialog[open]')
  const scope = modal ?? root
  const ancestors: Element[] = []
  for (let node = scope.parentElement; node && !modal; node = node.parentElement) ancestors.push(node)
  const nodes = [scope, ...Array.from(scope.querySelectorAll('*')), ...ancestors]
  const active = nodes.filter(el => el.clientHeight > 0 && el.scrollHeight > el.clientHeight + 1 &&
    (/auto|scroll/.test(getComputedStyle(el).overflowY) || el === document.scrollingElement))
  if (active.length > 1) issues.add('single_vertical_scroll_owner')
  if (active.some(a => active.some(b => a !== b && a.contains(b)))) issues.add('no_nested_scroll')
  if (document.documentElement.scrollWidth > innerWidth + 1 ||
    ancestors.some(el => el.scrollWidth > el.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(el).overflowX))) {
    issues.add('no_page_horizontal_overflow')
  }
  const field = document.activeElement
  if (field && scope.contains(field)) {
    const b = field.getBoundingClientRect()
    for (const x of [b.left + 2, b.right - 2]) for (const y of [b.top + 2, b.bottom - 2]) {
      if (!field.contains(document.elementFromPoint(x, y))) issues.add('focused_field_visible')
    }
  }
  const pinned = nodes.filter(el => el.clientHeight && ['sticky', 'fixed'].includes(getComputedStyle(el).position))
  for (const a of pinned) for (const b of pinned) {
    if (a.contains(b) || b.contains(a)) continue
    const x = a.getBoundingClientRect()
    const y = b.getBoundingClientRect()
    if (x.left < y.right && x.right > y.left && x.top < y.bottom && x.bottom > y.top) issues.add('sticky_regions_no_overlap')
  }
  if (!modal && ((innerWidth < 768 && root.getAttribute('data-mask-scroll') !== 'page')
    || active.some(el => el.hasAttribute('data-vertical-owner') && el.clientHeight < 160))) issues.add('scroll_fallback_available')
  if (modal && ![document.body, document.documentElement].some(el =>
    ['hidden', 'clip'].includes(getComputedStyle(el).overflowY) || getComputedStyle(el).position === 'fixed')) {
    issues.add('modal_background_locked')
  }
  return Array.from(issues)
}
