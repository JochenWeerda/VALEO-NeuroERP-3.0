import type { OptimizationResult } from '@/lib/api/rations-optimization'

export interface TmrDay {
  offered: string
  offeredDm: string
  refused: string
  refusedDm: string
}

function decimal(text: string) {
  const clean = text.trim()
  return /^\d+(?:[.,]\d+)?$/.test(clean) ? Number(clean.replace(',', '.')) : NaN
}

// Same planning limits as gfe_requirements. These do not validate a cow's actual intake.
export function withinModel(kg: number) {
  return kg >= 8 && kg <= 28.5
}

export function tmrIntake(day: TmrDay, cows: number): { error: string } | { kg: number; refusalsPct: number } {
  const offered = decimal(day.offered)
  const refused = decimal(day.refused)
  const offeredDm = decimal(day.offeredDm)
  const refusedDm = refused === 0 ? 0 : decimal(day.refusedDm)
  if (!Number.isSafeInteger(cows) || cows <= 0) return { error: 'Tierzahl der Gruppe prüfen.' }
  if (!Number.isFinite(offered) || !(offered > 0 && refused >= 0 && refused < offered)) {
    return { error: 'Vorlage und kleinere Restmenge in kg angeben. Ohne Reste 0 eintragen.' }
  }
  if (!(offeredDm > 0 && offeredDm <= 100) || (refused > 0 && !(refusedDm > 0 && refusedDm <= 100))) {
    return { error: 'Für jede gewogene Menge den eigenen TM-Gehalt über 0 bis 100 % angeben.' }
  }
  const consumed = (offered * offeredDm - refused * refusedDm) / 100
  if (consumed <= 0 || consumed > offered - refused + 1e-8) {
    return { error: 'TM- und Frischmassebilanz widersprechen sich. Wägung und Proben prüfen.' }
  }
  const kg = consumed / cows
  if (!withinModel(kg)) return { error: 'Außerhalb des Modellbereichs von 8 bis 28,5 kg TM. Zeitraum, Tierzahl und Analysen prüfen.' }
  return { kg: Math.round(kg * 100) / 100, refusalsPct: 100 * refused / offered }
}

interface Assessment {
  state: 'ok' | 'warn' | 'error'
  label: string
  reason: string
}

export function assessRation(r: OptimizationResult): Assessment {
  const checks = r.constraint_status ?? []
  const safety = r.sara_safety_reopt
  const report = r.preflight
  const blocker = report?.findings?.find(f => f.severity === 'blocker')
  if (safety?.triggered && safety.resolved !== true) {
    return { state: 'error', label: 'Pansenrisiko', reason: 'Struktur und Stärke prüfen und neu berechnen.' }
  }
  if (r.status !== 'optimal' || ['UNSAFE_REJECTED', 'SOLVER_ERROR', 'CONSTRAINT_CONFLICT', 'DATA_INCOMPLETE'].includes(r.result_status ?? '') ||
      report?.has_blocker || report?.blocker_count || blocker || checks.some(c => c.status === 'hard_violated' || (c.kind === 'hart' && c.fulfilled === false))) {
    return { state: 'error', label: 'Gesperrt', reason: blocker?.remediation || 'Eingaben und harte Grenzen in der Diagnose prüfen.' }
  }
  const a = r.attainability
  if (a?.meets_target === false || r.best_attainable_recovery?.triggered || r.result_status === 'TARGET_NOT_ATTAINABLE' || r.result_status === 'BEST_ATTAINABLE') {
    const axis = a?.limiting_axis === 'protein' ? 'Eiweißversorgung' : a?.limiting_axis === 'energy' ? 'Energieversorgung' : 'Milchziel'
    const gap = a?.target_gap
    const detail = gap != null && Number.isFinite(gap) && gap > 0 ? gap.toLocaleString('de-DE', { maximumFractionDigits: 2 }) + ' kg Milch je Kuh und Tag fehlen. ' : ''
    return { state: 'warn', label: 'Ziel prüfen', reason: detail + axis + ' und Futteranalysen prüfen.' }
  }
  const items = r.ration_items ?? []
  const dmi = r.nutrient_supply?.dmi_kg
  const sum = items.reduce((total, item) => total + item.kgdm, 0)
  if (!items.length || !Number.isFinite(dmi) || !withinModel(dmi) ||
      items.some(i => !Number.isFinite(i.kgfm) || !Number.isFinite(i.kgdm) || i.kgdm < 0 || i.kgfm < i.kgdm) ||
      Math.abs(sum - dmi) > 0.01 + items.length * 0.0005) {
    return { state: 'warn', label: 'Bilanz prüfen', reason: 'TM der Komponenten mit der Gesamtaufnahme abgleichen.' }
  }
  if (r.warnings?.length || report?.warning_count || report?.findings?.some(f => f.severity === 'warning') ||
      checks.some(c => c.status !== 'ok' || !c.fulfilled) || r.result_status === 'RELAXED_ACCEPTABLE') {
    return { state: 'warn', label: 'Hinweise prüfen', reason: 'Grenzwerte und Warnungen in der Diagnose prüfen.' }
  }
  if (!report?.ok || !checks.some(c => c.kind === 'hart') || r.result_status !== 'FEASIBLE_OPTIMAL' ||
      !a?.meets_target || !(a.target != null && a.target > 0 && Number.isFinite(a.target)) ||
      a.safe_attainable == null || !Number.isFinite(a.safe_attainable) ||
      !Number.isFinite(a.tolerance_kg) || a.tolerance_kg < 0 || a.safe_attainable + a.tolerance_kg < a.target) {
    return { state: 'warn', label: 'Nachweis offen', reason: 'Grenzen und erreichbare Milchmenge bestätigen.' }
  }
  return { state: 'ok', label: 'Ziel im Modell erreicht', reason: 'Aufnahme und Milchleistung im Stall kontrollieren.' }
}
