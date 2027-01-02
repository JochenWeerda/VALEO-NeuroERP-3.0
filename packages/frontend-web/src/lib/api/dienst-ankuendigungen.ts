import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/api-client'
import actionPermissions from '@/components/mask-builder/runtime/action-permissions.generated.json'
import type { User } from '@/lib/auth'

/** Dienstankuendigung (geaenderter Lohnparameter) wie `GET /api/v1/dienst-ankuendigungen`. */
export type DienstAnkuendigung = {
  id: string
  titel: string
  text: string
  wert_alt: number | null
  wert_neu: number | null
  einheit: string | null
  gueltig_ab: string
  anwendbar_ab_periode: string
  rueckwirkend: boolean
  rueckrechnung_grundlage: string | null
  quelle_fundstelle: string
  veroeffentlicht_am: string
  stand: 'offen' | 'zur_kenntnis_genommen'
}

export const DIENST_ANKUENDIGUNGEN_KEY = ['dienst-ankuendigungen', 'offen'] as const

export function useOffeneDienstAnkuendigungen(enabled: boolean) {
  return useQuery({
    queryKey: DIENST_ANKUENDIGUNGEN_KEY,
    queryFn: async () => (await apiClient.get<DienstAnkuendigung[]>('/api/v1/dienst-ankuendigungen?nur_offen=true')).data,
    enabled,
  })
}

/** Dieselbe Fachaktion wie die Zeilenaktion der Maske `personal/dienst-ankuendigungen`. */
export async function nehmeZurKenntnis(id: string): Promise<DienstAnkuendigung> {
  return (await apiClient.post<DienstAnkuendigung>(`/api/v1/dienst-ankuendigungen/${id}/kenntnisnahme`)).data
}

/**
 * Darf der Nutzer zur Kenntnis nehmen? Projektion der Serverrollen des Kommandowegs (`hr:write` der Maske);
 * der Server bleibt massgeblich.
 */
export function darfZurKenntnisNehmen(user: User | null): boolean {
  const gruppen = (actionPermissions.screens as Record<string, Record<string, string[][]>>)[
    'personal/dienst-ankuendigungen'
  ]?.['hr:write']
  const rollen = new Set(user?.roles ?? [])
  return Boolean(gruppen?.length && gruppen.every((gruppe) => gruppe.some((rolle) => rollen.has(rolle))))
}
