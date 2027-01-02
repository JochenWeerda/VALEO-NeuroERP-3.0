export const rights = ['rations.read', 'rations.calculate', 'rations.drafts.write', 'rations.ai.advice'] as const
export type Right = typeof rights[number]

export function toggleRight(selected: Right[], right: Right): Right[] {
  const index = rights.indexOf(right)
  if (selected.includes(right)) {
    return selected.filter(item => item !== right && (index > 1 || rights.indexOf(item) < index))
  }
  if (index < 0 || (index > 0 && !selected.includes(rights[0])) ||
      (index > 1 && !selected.includes(rights[1]))) return selected
  return [...selected, right]
}

export function selection(advisor: string, selected: Right[], duration: string, confirmed: boolean, now: number) {
  if (!confirmed || !advisor.trim() || !selected.includes(rights[0]) ||
      selected.some(item => !rights.includes(item)) || new Set(selected).size !== selected.length ||
      (selected.some(item => rights.indexOf(item) > 1) && !selected.includes(rights[1])) ||
      !['30', '90', 'unlimited'].includes(duration)) return null
  return {
    advisor_id: advisor, purpose: 'feeding_advice' as const, permissions: [...selected], confirmed: true,
    valid_until: duration === 'unlimited' ? null : new Date(now + Number(duration) * 86400000).toISOString(),
  }
}
