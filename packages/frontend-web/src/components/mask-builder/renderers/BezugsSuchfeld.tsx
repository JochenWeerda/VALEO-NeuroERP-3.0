import { useState } from 'react'
import type { ScreenFieldDefinition } from '../schema'
import type { RenderFieldPlan } from '../render-plan/types'
import { useFormStateContext } from '../runtime/FormStateContext'
import { mitBezug, useBezug } from '../runtime/BezugsKontext'
import { LookupField } from './LookupField'
import { SchnellanlageDialog } from './SchnellanlageDialog'

/**
 * Suchfeld mit eigenem Suchweg (``lookupEndpoint``) in Kopf und Eingabedialogen, z. B. die Abladestelle: Vorschlaege
 * des Belegpartners und, mit ``createEndpoint``, eine Schnellanlage, deren Ergebnis sofort gewaehlt ist.
 */
export function BezugsSuchfeld({ field, value, onChange }: {
  field: ScreenFieldDefinition
  value: unknown
  onChange?: (_value: unknown) => void
}): JSX.Element {
  const werte = useFormStateContext()?.values
  const bezug = useBezug()
  const [anlage, setAnlage] = useState(false)
  const [neu, setNeu] = useState<{ value: string; label: string } | null>(null)
  const suchweg = mitBezug(field.lookupEndpoint, werte, bezug)
  const anlageweg = mitBezug(field.createEndpoint, werte, bezug)
  const plan: RenderFieldPlan = {
    key: field.key, label: field.label, componentKind: 'lookup', dataPath: field.key, order: 0,
    required: Boolean(field.required), readOnly: Boolean(field.readOnly) || !onChange, visible: true,
    placeholder: suchweg ? field.placeholder : 'Erst den Partner wählen', minSearchChars: field.minSearchChars ?? 2,
    helpText: field.helpText, suggestOnFocus: field.suggestOnFocus,
  }
  return <>
    <LookupField field={plan} value={value} lookupEndpoint={suchweg}
      selectedLabel={neu && neu.value === String(value ?? '') ? neu.label : undefined}
      onSelect={onChange ? (next) => onChange(next) : undefined}
      create={onChange && anlageweg && field.createFields?.length
        ? { label: field.createLabel ?? 'Neu anlegen', onCreate: () => setAnlage(true) } : undefined} />
    {anlage && anlageweg ? <SchnellanlageDialog titel={field.createLabel ?? 'Neu anlegen'} endpunkt={anlageweg}
      felder={field.createFields ?? []} onAbbrechen={() => setAnlage(false)}
      onAngelegt={(eintrag) => { setNeu(eintrag); setAnlage(false); onChange?.(eintrag.value) }} /> : null}
  </>
}
