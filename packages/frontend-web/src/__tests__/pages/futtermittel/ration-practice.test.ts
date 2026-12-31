import { describe, expect, it } from 'vitest'
import { assessRation, tmrIntake } from '@/features/feed-advice/rationPractice'
import type { OptimizationResult } from '@/lib/api/rations-optimization'

const day = { offered: '2900', offeredDm: '42,0', refused: '145', refusedDm: '40' }

describe('24-Stunden-Bilanz', () => {
  it('zieht die TM der selektierten Reste vor dem Teilen durch die Tierzahl ab', () => {
    expect(tmrIntake(day, 58)).toEqual({ kg: 20, refusalsPct: 5 })
    expect(tmrIntake({ ...day, refused: '0', refusedDm: '' }, 58)).toEqual({ kg: 21, refusalsPct: 0 })
    expect(tmrIntake({ ...day, refusedDm: '40.5' }, 58)).toMatchObject({ kg: 19.99 })
  })
  it.each([0, -1, 0.5, 1, 200, NaN])('verwirft ungültige Tierzahl oder Aufnahme bei %s Tieren', cows => {
    expect(tmrIntake(day, cows)).toHaveProperty('error')
  })
  it.each([{ offered: '1e3' }, { offeredDm: '101' }, { refused: '2900' }, { refused: '-1' },
    { refusedDm: '' }, { refusedDm: '0' }, { refused: '' }, { refused: '2500', refusedDm: '1' },
    { refused: '2000', refusedDm: '80' }])('verwirft widersprüchliche Bilanz %o', input => {
    expect(tmrIntake({ ...day, ...input }, 58)).toHaveProperty('error')
  })
})

const valid: OptimizationResult = {
  status: 'optimal', result_status: 'FEASIBLE_OPTIMAL', warnings: [], constraint_report: [],
  preflight: { ok: true, has_blocker: false, findings: [] },
  constraint_status: [{ name: 'TM', kind: 'hart', class: 'A', unit: 'kg', target: 20, actual: 20, fulfilled: true, deviation_norm: 0, penalty_cost: 0, status: 'ok' }],
  attainability: { baseline_supported: null, target: 28, safe_attainable: 28, technical_max: null, limiting_axis: null, meets_target: true, target_gap: 0, tolerance_kg: 0.1, unit: 'kg_milk_day' },
  ration_items: [{ feed_id: 'tmr', name: 'Test', kgdm: 20, kgfm: 50, unit_cost: 0.2, total_cost: 4 }],
  nutrient_supply: { dmi_kg: 20, me_mj: 220, sidp_g: 2100, andfom_g: 4000, starch_g: 2500, sugar_g: 900, fat_g: 500, ca_g: 100, p_g: 80, na_g: 40, forage_share_pct: 65 },
}

describe('Modellbewertung', () => {
  it('setzt für eine positive Aussage Bilanz, Grenzen, Vorprüfung und Zielbeleg voraus', () => {
    expect(assessRation(valid).state).toBe('ok')
    for (const change of [{ preflight: undefined }, { constraint_status: [] }, { attainability: undefined },
      { result_status: undefined }, { warnings: ['Prüfen'] }, { ration_items: [] },
      { nutrient_supply: { ...valid.nutrient_supply, dmi_kg: 21 } }]) {
      expect(assessRation({ ...valid, ...change }).state).toBe('warn')
    }
  })
  it('benennt die Lücke und die begrenzende Achse', () => {
    const report = assessRation({ ...valid, attainability: { ...valid.attainability!, safe_attainable: 24.5, target_gap: 3.5, meets_target: false, limiting_axis: 'protein' } })
    expect(report.state).toBe('warn')
    expect(report.reason).toMatch(/3,5 kg Milch.*Eiweiß/)
  })
  it('sperrt trotz optimalem Solver bei harten Befunden', () => {
    expect(assessRation({ ...valid, result_status: 'UNSAFE_REJECTED' }).state).toBe('error')
    expect(assessRation({ ...valid, sara_safety_reopt: { triggered: true } }).state).toBe('error')
    expect(assessRation({ ...valid, preflight: { ...valid.preflight!, has_blocker: true } }).state).toBe('error')
    expect(assessRation({ ...valid, constraint_status: [{ ...valid.constraint_status![0], fulfilled: false }] }).state).toBe('error')
  })
})
