import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import routeAliases from '@/app/route-aliases.json'

type Eintrag = { path: string; module: string }

function sammeln(wert: unknown): Eintrag[] {
  if (Array.isArray(wert)) return wert.flatMap(sammeln)
  if (!wert || typeof wert !== 'object') return []
  const objekt = wert as Record<string, unknown>
  const eigene = typeof objekt.path === 'string' && typeof objekt.module === 'string'
    ? [{ path: objekt.path, module: objekt.module }] : []
  return [...eigene, ...Object.values(objekt).flatMap(sammeln)]
}

/** Altrouten ohne Verweis in der Oberflaeche, deren Liste die ID nicht kennt. Nur kuerzen, nie erweitern. */
const ALTLAST = ['fibu/sachkonto/:id', 'personal/stundenzettel/:id', 'vertrag/:id']

describe('Detailrouten', () => {
  it('reichen die ID aus der Route an die Maske weiter', () => {
    // Bis 21.12.2026 zeigte /artikel/{id} die Artikelmaske ohne Artikel: die Seite war eine Liste ohne useParams.
    const ohneId = sammeln(routeAliases)
      .filter(({ path }) => path.includes(':') && !path.startsWith('dev/'))
      .filter(({ module }) => {
        const datei = resolve(__dirname, '..', `${module.replace('@/', '')}.tsx`)
        if (!existsSync(datei)) return false
        const quelle = readFileSync(datei, 'utf-8')
        return quelle.includes('NativeListPage') && !quelle.includes('useParams')
      })
      .map(({ path }) => path)
    expect([...new Set(ohneId)].sort()).toEqual(ALTLAST)
  })
})
