// Only used by the MUSE capture browser. No backend writes.
export const examples = {
  '/api/v1/pos/klaerfaelle': [
    { id: 'demo-1', erstellt_am: '2026-09-10T09:00:00Z', anlass_text: 'Preisabweichung', beleg: 'DEMO-BON-101', text: 'Notbon für 4 Sack Weizen mit Tagespreis abgleichen', erledigt: false },
    { id: 'demo-2', erstellt_am: '2026-09-10T08:30:00Z', anlass_text: 'Kassentag', beleg: 'DEMO-BON-102', text: 'Nachbuchung nach Netzausfall prüfen', erledigt: true, erledigt_von: 'Musterkasse', erledigung: 'Kassentag bestätigt', erledigt_am: '2026-09-10T10:00:00Z' },
  ],
  '/api/v1/billing-batches/summary': { draft: 1, validated: 1, released: 0, running: 0, partial_failed: 0, failed_lines: 0 },
  '/api/v1/billing-batches': [
    { id: 'demo-3', created_at: '2026-09-10T09:00:00Z', batch_number: 'DEMO-RE-101', batch_type: 'invoice', description: 'Faktura Saatgut', total_lines: 3, processed_lines: 0, failed_lines: 0, total_amount: 1480.50, maker: 'Mustervertrieb', status: 'draft' },
    { id: 'demo-4', created_at: '2026-09-09T08:00:00Z', batch_number: 'DEMO-RE-102', batch_type: 'invoice', description: 'Faktura Futtermittel', total_lines: 5, processed_lines: 0, failed_lines: 0, total_amount: 3200, maker: 'Mustervertrieb', status: 'validated' },
  ],
  '/api/v1/billing-batches/lines': [],
} as const

export function exampleResponse(path: string) {
  const key = path.replace(/\/$/, '')
  if (!Object.hasOwn(examples, key)) return undefined
  const value = examples[key as keyof typeof examples]
  return Array.isArray(value) ? { items: value, total: value.length } : value
}
