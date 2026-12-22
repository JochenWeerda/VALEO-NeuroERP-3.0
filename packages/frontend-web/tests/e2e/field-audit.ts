// Self-contained: Playwright serializes this function into the document.
export function auditFields(root: Element): string[] {
  const issues = new Set<string>()
  const fields = Array.from(root.querySelectorAll<HTMLElement>('[data-meridian-field]'))
    .filter(field => field.offsetWidth && field.offsetHeight)
  const gaps: number[] = []
  for (const [index, field] of fields.entries()) {
    const key = field.dataset.meridianField
    const box = field.getBoundingClientRect()
    const control = field.querySelector('input,textarea,select')
    if (control && control.getBoundingClientRect().right > box.right + 1) issues.add(`control_overflow:${  key}`)
    for (const label of field.querySelectorAll('label,legend,[role="alert"]')) {
      const rect = label.getBoundingClientRect()
      const style = getComputedStyle(label)
      if (rect.right > box.right + 1 || (style.overflowX !== 'visible' && label.clientWidth && label.scrollWidth > label.clientWidth + 1) ||
          (style.overflowY !== 'visible' && label.clientHeight && label.scrollHeight > label.clientHeight + 1)) issues.add(`clipped_label:${  key}`)
    }
    const size = field.dataset.fieldSize
    if (size && innerWidth >= 640 && ['micro', 'xs', 'sm'].includes(size) && box.width > 24 * parseFloat(getComputedStyle(field).fontSize)) {
      issues.add(`oversized_field:${  key}`)
    }
    const next = fields[index + 1]
    if (next && field.parentElement === next.parentElement) {
      const rect = next.getBoundingClientRect()
      if (Math.abs(rect.top - box.top) < 1) gaps.push(rect.left - box.right)
    }
    for (const other of fields.slice(index + 1)) {
      if (field.contains(other)) continue
      const rect = other.getBoundingClientRect()
      if (box.left < rect.right - 1 && rect.left < box.right - 1 && box.top < rect.bottom - 1 && rect.top < box.bottom - 1) {
        issues.add(`overlap:${  key  }/${  other.dataset.meridianField}`)
      }
    }
  }
  if (gaps.some(gap => gap > root.clientWidth / 3)) issues.add('excessive_gap')
  if (gaps.length > 1 && Math.max(...gaps) - Math.min(...gaps) > 8) issues.add('uneven_gaps')
  return [...issues]
}
