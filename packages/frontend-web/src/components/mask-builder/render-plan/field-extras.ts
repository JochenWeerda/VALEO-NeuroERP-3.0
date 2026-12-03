import type { ScreenFieldDefinition, ScreenTableColumn } from '../schema'

type FeldZusatz = Pick<ScreenFieldDefinition, 'unit' | 'unitField' | 'format' | 'computed' | 'lookupEndpoint' | 'suggestOnFocus' | 'fillEndpoint'
  | 'createEndpoint' | 'createLabel' | 'createFields'>
type SpaltenZusatz = Pick<ScreenTableColumn, 'unit' | 'unitField' | 'displayUnit' | 'pricePer' | 'displayPricePer' | 'computed' | 'aggregate'>

/** Einheit, Format und Rechenregel eines Felds; jede Abbildung Definition <-> Plan reicht sie gleich weiter. */
export function fieldExtras(field: FeldZusatz): FeldZusatz {
  return {
    ...(field.unit !== undefined ? { unit: field.unit } : {}),
    ...(field.unitField !== undefined ? { unitField: field.unitField } : {}),
    ...(field.format !== undefined ? { format: field.format } : {}),
    ...(field.computed !== undefined ? { computed: field.computed } : {}),
    // Suchfeld mit eigenem Suchweg und Schnellanlage (Abladestelle, Artikel in der Position).
    ...(field.lookupEndpoint !== undefined ? { lookupEndpoint: field.lookupEndpoint } : {}),
    ...(field.suggestOnFocus !== undefined ? { suggestOnFocus: field.suggestOnFocus } : {}),
    ...(field.fillEndpoint !== undefined ? { fillEndpoint: field.fillEndpoint } : {}),
    ...(field.createEndpoint !== undefined ? { createEndpoint: field.createEndpoint } : {}),
    ...(field.createLabel !== undefined ? { createLabel: field.createLabel } : {}),
    ...(field.createFields !== undefined ? { createFields: field.createFields } : {}),
  }
}

export function columnExtras(column: SpaltenZusatz): SpaltenZusatz {
  return {
    ...(column.unit !== undefined ? { unit: column.unit } : {}),
    ...(column.unitField !== undefined ? { unitField: column.unitField } : {}),
    ...(column.displayUnit !== undefined ? { displayUnit: column.displayUnit } : {}),
    ...(column.pricePer !== undefined ? { pricePer: column.pricePer } : {}),
    ...(column.displayPricePer !== undefined ? { displayPricePer: column.displayPricePer } : {}),
    ...(column.computed !== undefined ? { computed: column.computed } : {}),
    ...(column.aggregate !== undefined ? { aggregate: column.aggregate } : {}),
  }
}
