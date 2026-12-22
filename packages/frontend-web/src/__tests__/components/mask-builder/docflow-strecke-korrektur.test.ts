import { describe, expect, it } from 'vitest'
import { docflowCommandResult, prepareDocflowCommand } from '@/components/mask-builder/runtime/docflow-command-adapter'
import { docflowKorrekturInput, isDocflowKorrektur } from '@/components/mask-builder/runtime/docflow-korrektur-input'
import type { ScreenActionDefinition } from '@/components/mask-builder/schema'

// Z2d (08.12.2026): Streckenlieferung bestaetigen, Sammelrechnung, Preis/Menge laut Rechnung.
const opts = (key: string) => ({ screenId: 'beleg/purchase-invoice', entityId: 'doc-1', permissions: [],
  entityData: { version: 3, aktionen: [{ key, erlaubt: true }] } })

const korrektur: ScreenActionDefinition = { key: 'positionen_korrigieren', label: 'Preis/Menge laut Rechnung', method: 'PATCH',
  commandEndpoint: '/api/v1/docflow/{entity_id}/items',
  commandBinding: { adapter: 'docflow.v1', command: 'position_korrigieren', preview: false } }

describe('Strecke und Rechnungspruefung im Belegdialog', () => {
  it('bestaetigt die Streckenlieferung mit Lieferdatum, Version und Idempotenz', () => {
    const action: ScreenActionDefinition = { key: 'strecke_bestaetigen', label: 'Streckenlieferung bestaetigen', method: 'POST',
      commandEndpoint: '/api/v1/docflow/{entity_id}/strecke-bestaetigen',
      commandBinding: { adapter: 'docflow.v1', command: 'strecke_bestaetigen', preview: false } }
    const result = prepareDocflowCommand(action, { actionKey: action.key, mode: 'execute', payload: { liefer_datum: '2026-12-28' } },
      opts(action.key), 'schluessel-123')
    expect(result).toEqual({ url: '/api/v1/docflow/doc-1/strecke-bestaetigen', method: 'POST',
      body: { liefer_datum: '2026-12-28', expected_version: 3, idempotency_key: 'schluessel-123' } })
  })
  it('uebernimmt einen weiteren Wareneingang per Belegnummer', () => {
    const action: ScreenActionDefinition = { key: 'quelle_uebernehmen', label: 'Wareneingang uebernehmen', method: 'POST',
      commandEndpoint: '/api/v1/docflow/{entity_id}/quellen',
      commandBinding: { adapter: 'docflow.v1', command: 'quelle_uebernehmen', preview: false } }
    const result = prepareDocflowCommand(action, { actionKey: action.key, mode: 'execute', payload: { quelle: 'GRN-2026-000002' } },
      opts(action.key), 'schluessel-123')
    expect(result.body).toEqual({ quelle: 'GRN-2026-000002', expected_version: 3, idempotency_key: 'schluessel-123' })
  })
  it('korrigiert Positionen per PATCH und schickt nur Kennung, Menge und Preis', () => {
    const result = prepareDocflowCommand(korrektur, { actionKey: korrektur.key, mode: 'execute', payload: {
      grund: 'laut Rechnung', positionen: [{ item_id: 'i-1', line_number: 1, article_number: 'KAS', unit: 't', quantity: 25, unit_price: 323 }] } },
    opts(korrektur.key), 'schluessel-123')
    expect(result.method).toBe('PATCH')
    expect(result.body).toEqual({ grund: 'laut Rechnung', positionen: [{ item_id: 'i-1', quantity: 25, unit_price: 323 }],
      expected_version: 3, idempotency_key: 'schluessel-123' })
  })
  it('fuellt die Korrekturtabelle nur aus dem aktuellen, ungebuchten Beleg', () => {
    const beleg = { id: 'doc-1', version: 3, status: 'open', items: [{ id: 'i-1', line_number: 1, article_number: 'KAS',
      unit: 't', quantity: 25, unit_price: 320, source_line_id: 'gr-1' }] }
    expect(isDocflowKorrektur(korrektur)).toBe(true)
    expect(docflowKorrekturInput(korrektur, beleg, 'doc-1', 3)).toEqual({ grund: '', positionen: [
      { item_id: 'i-1', line_number: 1, article_number: 'KAS', unit: 't', quantity: 25, unit_price: 320 }] })
    for (const falsch of [{ ...beleg, version: 4 }, { ...beleg, status: 'posted' }, { ...beleg, id: 'fremd' }, { ...beleg, items: null }]) {
      expect(() => docflowKorrekturInput(korrektur, falsch, 'doc-1', 3)).toThrow()
    }
  })
  it('schickt die Sachkunde-Vorlage ohne Belegversion und prueft die Antwort', () => {
    const action: ScreenActionDefinition = { key: 'sachkunde_vorlage', label: 'Sachkunde-Vorlage erfassen', method: 'POST',
      commandEndpoint: '/api/v1/docflow/{entity_id}/psm-sachkunde/vorlage',
      commandBinding: { adapter: 'docflow.v1', command: 'psm.sachkunde_vorlage', preview: false } }
    const payload = { inhaber_name: 'Erika Probe', nachweis_nr: 'SYN-1', ausstellende_stelle: 'SYN', ausweis_geprueft: true, abholer: 'erwerber' }
    const req = { actionKey: action.key, mode: 'execute' as const, payload }
    expect(prepareDocflowCommand(action, req, opts(action.key), 'schluessel-123')).toEqual({ method: 'POST',
      url: '/api/v1/docflow/doc-1/psm-sachkunde/vorlage', body: { ...payload, vollmacht_geprueft: false } })
    expect(docflowCommandResult(action, req, opts(action.key), { id: 'p-1', grundlage: 'vorlage' }).success).toBe(true)
    expect(docflowCommandResult(action, req, opts(action.key), {}).success).toBe(false)
  })
  it('lehnt unbekannte Eingaben ab', () => {
    expect(() => prepareDocflowCommand(korrektur, { actionKey: korrektur.key, mode: 'execute', payload: { betrag: 1 } },
      opts(korrektur.key), 'schluessel-123')).toThrow()
  })
})
