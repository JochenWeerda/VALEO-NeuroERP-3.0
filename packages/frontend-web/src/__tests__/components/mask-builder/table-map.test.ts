import { describe, expect, it } from 'vitest'
import { tabellenKarte } from '@/components/mask-builder/renderers/table-map'

describe('tabellenKarte', () => {
  it('macht Zeilen mit gueltigen Koordinaten zu Punkten und laesst die anderen weg', () => {
    const ebene = tabellenKarte({ latField: 'breite', lonField: 'laenge', labelField: 'anschrift' }, 'Standort', [
      { breite: '53.231100', laenge: '7.461200', anschrift: 'Deichweg 3, 26789 Leer' },
      { breite: '', laenge: '', anschrift: 'nicht geokodiert' },
      { breite: '123', laenge: '7', anschrift: 'ungueltig' },
      { breite: 52.5, laenge: '13,4', anschrift: 'Komma' },
    ])
    expect(ebene.name).toBe('Standort')
    expect(ebene.data.features.map((f) => f.geometry.coordinates)).toEqual([[7.4612, 53.2311], [13.4, 52.5]])
    expect(ebene.data.features[0].properties.name).toBe('Deichweg 3, 26789 Leer')
  })
})
