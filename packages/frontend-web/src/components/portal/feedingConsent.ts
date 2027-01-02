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

type Grant = NonNullable<ReturnType<typeof selection>>
type Withdrawal = { id: string, version: number }

export function matchesReceipt(raw: unknown, advisor: string, expected: Grant | Withdrawal): boolean {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return false
  const receipt = raw as Record<string, unknown>
  const id = receipt.mandate_id
  if (typeof id !== 'string' || !id || id.trim() !== id ||
      receipt.advisor_id !== advisor || receipt.purpose !== 'feeding_advice') return false
  if ('id' in expected) {
    return receipt.status === 'revoked' && id === expected.id &&
      Number.isSafeInteger(expected.version) && expected.version > 0 &&
      Number.isSafeInteger(receipt.mandate_version) && receipt.mandate_version === expected.version + 1
  }
  const permissions = receipt.permissions
  return receipt.status === 'active' && receipt.mandate_version === 1 &&
    expected.advisor_id === advisor && receipt.valid_until === expected.valid_until &&
    Array.isArray(permissions) && permissions.length === expected.permissions.length &&
    expected.permissions.every(right => permissions.includes(right))
}
