import type { ScreenActionDefinition } from '../schema'

/** Z2d (08.12.2026): Preis/Menge laut Rechnung - die Positionen der ungebuchten Eingangsrechnung als Tabelle. */
export function isDocflowKorrektur(action?: ScreenActionDefinition): boolean {
  return action?.commandBinding?.adapter === 'docflow.v1' && action.commandBinding.command === 'position_korrigieren'
}

/** Nur der kanonische Beleg derselben Version; der Bezug je Position bleibt serverseitig (item_id). */
export function docflowKorrekturInput(action: ScreenActionDefinition, response: unknown,
  entityId: string, version: number | undefined): Record<string, unknown> {
  const beleg = response as Record<string, unknown> | null
  if (!isDocflowKorrektur(action) || action.method !== 'PATCH' || action.commandEndpoint !== '/api/v1/docflow/{entity_id}/items' ||
    !Number.isInteger(version) || beleg?.id !== entityId || beleg.version !== version ||
    !['draft', 'open'].includes(String(beleg.status)) || !Array.isArray(beleg.items)) {
    throw new Error('Belegkontext ist unvollstaendig oder veraltet. Bitte neu laden.')
  }
  return {
    grund: '',
    positionen: beleg.items.map(item => {
      const zeile = item as Record<string, unknown>
      return { item_id: zeile.id, line_number: zeile.line_number, article_number: zeile.article_number,
        unit: zeile.unit, quantity: zeile.quantity, unit_price: zeile.unit_price }
    }),
  }
}
