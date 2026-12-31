import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Rationsoptimierung from '@/components/mask-builder/specialized/feed/ration-optimization-surface'
import type { OptimizationResult } from '@/lib/api/rations-optimization'

const api = vi.hoisted(() => ({ feeds: vi.fn(), demo: vi.fn(), optimize: vi.fn(), group: vi.fn(), readiness: vi.fn(), draft: vi.fn(), transition: vi.fn() }))
vi.mock('@/components/mask-builder/specialized/intake/domain-data', () => ({
  useDomainIdentity: () => ({ tenantId: 'test-tenant', actor: 'test-actor' }),
}))

vi.mock('@/lib/api/rations-optimization', async importOriginal => ({
  ...await importOriginal<typeof import('@/lib/api/rations-optimization')>(),
  fetchFeeds: api.feeds, optimizeDemo: api.demo, optimizeFromProfile: api.optimize,
  fetchDlgInfo: vi.fn(async () => ({})), fetchFeedingControlLogs: vi.fn(async () => []),
}))
const savedGroups = vi.hoisted(() => vi.fn())
vi.mock('@/lib/api/rations-lifecycle', () => ({
  fetchFeedingGroups: savedGroups,
  ensureFeedingGroup: api.group, evaluateFeedReadiness: api.readiness,
  createRationDraft: api.draft, transitionRationVersion: api.transition,
}))

function result(): OptimizationResult {
  return { status: 'optimal', total_cost_eur_day: 5.25,
    ration_items: [{ feed_id: 'mais', name: 'Synthetische Maissilage', kgfm: 20, kgdm: 7, unit_cost: 0.2, total_cost: 4 }],
    nutrient_supply: { dmi_kg: 22, me_mj: 220, sidp_g: 2100, andfom_g: 4000, starch_g: 2500, sugar_g: 900, fat_g: 500, ca_g: 100, p_g: 80, na_g: 40, forage_share_pct: 65 },
    constraint_report: [], warnings: ['Synthetischer Pruefhinweis'],
  }
}
function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: false } } })
  return render(<QueryClientProvider client={client}><Rationsoptimierung /></QueryClientProvider>)
}
async function demo() {
  mount()
  await waitFor(() => expect(api.feeds).toHaveBeenCalledOnce())
  vi.useFakeTimers()
  fireEvent.click(screen.getByRole('button', { name: 'Demo starten' }))
  await act(async () => { await vi.advanceTimersByTimeAsync(5000) })
  vi.useRealTimers()
  await waitFor(() => expect(api.demo).toHaveBeenCalledOnce())
  await screen.findByText('Synthetische Maissilage')
}
async function calculate() {
  mount()
  await waitFor(() => expect(api.feeds).toHaveBeenCalledOnce())
  fireEvent.click(screen.getByRole('button', { name: 'Neue Ration' }))
  fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
  fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
  fireEvent.click(screen.getByRole('button', { name: 'Optimierung starten' }))
  await waitFor(() => expect(api.optimize).toHaveBeenCalledOnce())
  await screen.findByText('Synthetische Maissilage')
}
beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  api.feeds.mockResolvedValue([])
  savedGroups.mockResolvedValue([])
  api.demo.mockResolvedValue(result())
  api.optimize.mockResolvedValue(result())
})
afterEach(() => { cleanup(); vi.useRealTimers() })

describe('Rationsberatung aus Sicht des Bearbeiters', () => {
  it('nutzt das Bestandsprofil und verhindert eine Einreichung nach Revisionswechsel', async () => {
    const saved = { id: 'real', revision: 3, name: 'Testbetrieb', active: true, profile_code: 'mid_lactation_cow',
      animal_type: 'dairy_cow', valid_from: '2020-01-01', animal_count: 55, days_in_milk: 150, body_mass_kg: 680,
      lactation_number: 3, target_milk_kg: 29, milk_fat_pct: 4.2, milk_protein_pct: 3.4, feeding_system: 'PMR' }
    savedGroups.mockResolvedValue([saved, { ...saved, id: 'dry', name: 'Trocken-Gruppe', profile_code: 'dry_close_up' }])
    mount()
    fireEvent.click(screen.getByRole('button', { name: 'Neue Ration' }))
    await screen.findByRole('option', { name: /Testbetrieb/ })
    expect(screen.queryByRole('option', { name: /Trocken-Gruppe/ })).toBeNull()
    fireEvent.change(screen.getByLabelText('Gruppe'), { target: { value: 'saved:real' } })
    fireEvent.change(screen.getByLabelText('TM-Aufnahme (kg)'), { target: { value: '21' } })
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    fireEvent.click(screen.getByRole('button', { name: 'Optimierung starten' }))
    await screen.findByText('Synthetische Maissilage')
    expect(api.optimize.mock.calls[0][0]).toMatchObject({ body_weight_kg: 680, milk_kg_day: 29, milk_fat_pct: 4.2, feeding_type: 'PMR',
      target_dmi_kg: 21, wizard_dmi_min_kg: 20.5, wizard_dmi_max_kg: 21.5 })
    savedGroups.mockResolvedValue([{ ...saved, revision: 4 }])
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    fireEvent.click(screen.getByRole('button', { name: 'Zur Pruefung einreichen' }))
    expect(await screen.findByText(/Bestandsgruppe geändert/)).toBeTruthy()
    expect(api.group).not.toHaveBeenCalled()
    expect(api.draft).not.toHaveBeenCalled()
  })

  it('übergibt die gemessene TM ohne Aufschlag und stoppt bei geänderter Tierzahl', async () => {
    api.optimize.mockResolvedValue({ ...result(), nutrient_supply: { ...result().nutrient_supply, dmi_kg: 20 } })
    api.group.mockResolvedValue({ id: 'group', name: 'Test', animal_count: 81 })
    mount()
    fireEvent.click(screen.getByRole('button', { name: 'Neue Ration' }))
    fireEvent.change(screen.getByLabelText('Anzahl Kühe'), { target: { value: '80' } })
    fireEvent.click(screen.getByLabelText('Aufnahme aus Vorlage und Restfutter berechnen'))
    const next = screen.getByRole('button', { name: 'Weiter' }) as HTMLButtonElement
    expect(next.disabled).toBe(true)
    for (const [label, value] of [['Vorlage (kg frisch)', '4000'], ['TM Vorlage (%)', '42,0'], ['Rest (kg frisch)', '200'], ['TM Rest (%)', '40']]) {
      fireEvent.change(screen.getByLabelText(label), { target: { value } })
    }
    expect(screen.getByText('20,00 kg TM je Kuh und Tag')).toBeTruthy()
    fireEvent.click(next)
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    fireEvent.click(screen.getByRole('button', { name: 'Optimierung starten' }))
    await screen.findByText('Synthetische Maissilage')
    expect(api.optimize.mock.calls[0][0]).toMatchObject({ target_dmi_kg: 20, wizard_dmi_min_kg: 20, wizard_dmi_max_kg: 20 })
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    fireEvent.click(screen.getByRole('button', { name: 'Zur Pruefung einreichen' }))
    expect(await screen.findByText(/Tierzahl weicht von der 24-Stunden-Bilanz ab/)).toBeTruthy()
    expect(api.draft).not.toHaveBeenCalled()
  })

  it('verwirft die Futtertischbilanz bei Wechsel auf PMR', () => {
    mount()
    fireEvent.click(screen.getByRole('button', { name: 'Neue Ration' }))
    fireEvent.click(screen.getByLabelText('Aufnahme aus Vorlage und Restfutter berechnen'))
    fireEvent.click(screen.getByRole('button', { name: 'PMR' }))
    expect(screen.queryByLabelText('TM Vorlage (%)')).toBeNull()
    expect((screen.getByRole('button', { name: 'Weiter' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('unterdrückt Erlös aus Zielmilch oder ECM und sperrt unsichere Solver-Lösungen', async () => {
    api.optimize.mockResolvedValue({ ...result(), result_status: 'UNSAFE_REJECTED', ecm_supply_kg_day: 38 })
    await calculate()
    expect(screen.getByText('Milchleistung oder Kosten nicht belegt')).toBeTruthy()
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    expect((screen.getByRole('button', { name: 'Zur Pruefung einreichen' }) as HTMLButtonElement).disabled).toBe(true)
    expect(api.group).not.toHaveBeenCalled()
  })

  it('sperrt Ergebnisansichten vor Berechnung und erlaubt Abbruch des Wizards', async () => {
    mount()
    expect((within(screen.getByRole('navigation')).getByRole('button', { name: 'Diagnose' }) as HTMLButtonElement).disabled).toBe(true)
    expect((within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Neue Ration' }))
    expect(screen.getByText('Leistungsziel')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(screen.getByRole('button', { name: 'Demo starten' })).toBeTruthy()
    expect(api.optimize).not.toHaveBeenCalled()
    expect(api.draft).not.toHaveBeenCalled()
  })

  it('zeigt Solverantwort, Diagnose und Review ohne Demo-Geschaeftswirkung', async () => {
    await demo()
    expect(screen.getAllByText('Synthetischer Pruefhinweis').length).toBeGreaterThan(0)
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Diagnose' }))
    expect(screen.getAllByText(/Tierwohl/).length).toBeGreaterThan(0)
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    const submit = screen.getByRole('button', { name: 'Zur Pruefung einreichen' }) as HTMLButtonElement
    expect(submit.disabled).toBe(true)
    fireEvent.click(submit)
    expect(api.group).not.toHaveBeenCalled()
    expect(api.draft).not.toHaveBeenCalled()
    expect(api.transition).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Zurücksetzen' }))
    expect((within(screen.getByRole('navigation')).getByRole('button', { name: 'Diagnose' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('reicht eine eigene optimale Beratung ein und zeigt einen Speicherfehler ohne Freigabe', async () => {
    api.group.mockResolvedValue({ id: 'synthetic-group', name: 'Testgruppe', animal_count: 80 })
    api.readiness.mockResolvedValue({ ready: true })
    api.draft.mockRejectedValue(new Error('Synthetischer Speicherfehler'))
    await calculate()
    expect(api.demo).not.toHaveBeenCalled()
    expect(api.optimize.mock.calls[0][0]).toMatchObject({ breed: 'Holstein', milk_kg_day: 38, feeding_type: 'TMR' })
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    const submit = screen.getByRole('button', { name: 'Zur Pruefung einreichen' }) as HTMLButtonElement
    expect(submit.disabled).toBe(false)
    fireEvent.click(submit)
    await waitFor(() => expect(api.draft).toHaveBeenCalledOnce())
    expect(api.readiness).toHaveBeenCalledWith({ mobile: expect.objectContaining({
      group: { id: 'synthetic-group', name: 'Testgruppe', count: 80 },
      components: [{ feed_id: 'mais', name: 'Synthetische Maissilage', soll_kg: 1600 }],
    }) })
    expect(api.draft).toHaveBeenCalledWith(expect.objectContaining({ group_id: 'synthetic-group', source: 'solver',
      snapshot: expect.objectContaining({ schema_version: 1, optimization_result: result() }),
    }))
    expect(api.transition).not.toHaveBeenCalled()
    expect(await screen.findByRole('alert')).toHaveTextContent('Synthetischer Speicherfehler')
  })

  it('verhindert Einreichung bei nicht loesbarem Solverergebnis', async () => {
    api.optimize.mockResolvedValue({ ...result(), status: 'infeasible' })
    await calculate()
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    const submit = screen.getByRole('button', { name: 'Zur Pruefung einreichen' }) as HTMLButtonElement
    expect(submit.disabled).toBe(true)
    fireEvent.click(submit)
    expect(api.group).not.toHaveBeenCalled()
    expect(api.draft).not.toHaveBeenCalled()
  })

  it('beginnt nach einer Demo eine eigene Beratung ohne einreichbare alte Ergebnisse', async () => {
    await demo()
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Neue Ration' }))
    expect((within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }))
    fireEvent.click(screen.getByRole('button', { name: 'Optimierung starten' }))
    await waitFor(() => expect(api.optimize).toHaveBeenCalledOnce())
    await screen.findByText('Synthetische Maissilage')
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    expect((screen.getByRole('button', { name: 'Zur Pruefung einreichen' }) as HTMLButtonElement).disabled).toBe(false)
    expect(api.draft).not.toHaveBeenCalled()
  })

  it.each([0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY])('verwirft ungueltige bestaetigte Tieranzahl %s vor Folgeauftraegen', async count => {
    api.group.mockResolvedValue({ id: 'synthetic-group', name: 'Testgruppe', animal_count: count })
    await calculate()
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    fireEvent.click(screen.getByRole('button', { name: 'Zur Pruefung einreichen' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('keine gültige Tieranzahl')
    expect(api.readiness).not.toHaveBeenCalled()
    expect(api.draft).not.toHaveBeenCalled()
    expect(api.transition).not.toHaveBeenCalled()
  })

  it('sendet den bestaetigten Versionsbezug nur zur fachlichen Pruefung und zeigt deren Ablehnung', async () => {
    api.group.mockResolvedValue({ id: 'synthetic-group', name: 'Testgruppe', animal_count: 58 })
    api.readiness.mockResolvedValue({ ready: true })
    api.draft.mockResolvedValue({ id: 'synthetic-ration', latest_version_id: 'synthetic-version' })
    api.transition.mockRejectedValue(new Error('Vier-Augen-Pruefung erforderlich'))
    await calculate()
    fireEvent.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Review & Freigabe' }))
    fireEvent.click(screen.getByRole('button', { name: 'Zur Pruefung einreichen' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Vier-Augen-Pruefung erforderlich')
    expect(api.transition).toHaveBeenCalledExactlyOnceWith({ versionId: 'synthetic-version', expectedStatus: 'draft', targetStatus: 'in_review', reason: 'Vom Ersteller zur fachlichen Pruefung eingereicht.' })
  })
})
