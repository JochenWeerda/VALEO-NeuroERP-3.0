import { useRef, useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { apiClient, getAxiosErrorMessage } from '@/lib/api-client'
import type { ScreenFieldDefinition } from '../schema'
import type { RenderFieldPlan } from '../render-plan/types'
import { useFormStateContext } from '../runtime/FormStateContext'
import { useBezug, zeilenWeg } from '../runtime/BezugsKontext'
import { validTableInputStructure } from '../runtime/table-input-contract'
import { vorbelegungAnwenden, vorbelegungHinweise, type PositionsVorbelegung } from '../runtime/positions-vorbelegung'
import { LookupField } from './LookupField'

type Hinweis = { text: string; warnung?: boolean }

/** Structured form values only. Domain calculations and persistence stay server-side. */
export function TableFieldRenderer({ field, value, onChange, renderCell }: {
  field: ScreenFieldDefinition
  value: unknown
  onChange?: (value: unknown) => void
  renderCell: (field: ScreenFieldDefinition, value: unknown, onChange?: (value: unknown) => void) => ReactNode
}) {
  const formState = useFormStateContext()
  const bezug = useBezug()
  // Hinweise je Zeile (Lager, letzte Preise, Chargen) - Anzeige, nicht Teil der Nutzdaten.
  const [hinweise, setHinweise] = useState<Record<number, Hinweis[]>>({})
  const aktuell = useRef<Record<string, unknown>[]>([])
  const columns = field.rowFields ?? []
  const rows = value == null ? [] : value
  const limit = field.tableEditing?.maxRows ?? 200
  if (!validTableInputStructure(field, value)) return <div role="alert" className="text-destructive">{field.label}: Tabellenstruktur oder Zeilenlimit ist ungültig.</div>
  const records = rows as Record<string, unknown>[]
  aktuell.current = records
  const editable = !field.readOnly && Boolean(onChange)
  const spalten = new Set(columns.map(column => column.key))
  const changeCell = (index: number, column: ScreenFieldDefinition, next: unknown) => {
    if (!editable || column.readOnly) return
    let parsed = next
    if (['number', 'currency', 'percentage'].includes(column.type) && typeof next === 'string') {
      parsed = next.trim() === '' ? null : Number.isFinite(Number(next)) ? Number(next) : next
    }
    onChange?.(records.map((row, i) => i === index ? { ...row, [column.key]: parsed } : row))
  }
  /** Artikelwahl: Wert setzen, dann die Zeile aus dem Stamm vorbelegen (Lesezugriff, idempotent). */
  const waehleArtikel = async (index: number, column: ScreenFieldDefinition, artikel: string) => {
    onChange?.(records.map((row, i) => i === index ? { ...row, [column.key]: artikel } : row))
    setHinweise(alt => ({ ...alt, [index]: [] }))
    if (!artikel || !column.fillEndpoint) return
    const werte = formState?.values ?? {}
    // Partner aus dem Formular (neuer Beleg) oder aus dem offenen Beleg (Dialog "Beleg bearbeiten").
    const partner = String(werte.customer_id ?? werte.supplier_id ?? bezug.partner ?? '') || undefined
    try {
      const { data } = await apiClient.get<PositionsVorbelegung>(column.fillEndpoint, {
        // Belegwaehrung: der Server rechnet den Preisvorschlag mit dem EZB-Tageskurs um.
        params: { artikel, partner, menge: Number(records[index]?.quantity) || 1,
          waehrung: typeof werte.currency === 'string' && werte.currency ? werte.currency : undefined } })
      // Die Antwort kommt spaeter: auf den dann aktuellen Zeilen aufsetzen, nur wenn der Artikel noch derselbe ist.
      const jetzt = aktuell.current
      if (jetzt[index]?.[column.key] !== artikel) return
      onChange?.(jetzt.map((row, i) => i === index ? vorbelegungAnwenden(row, data, spalten) : row))
      setHinweise(alt => ({ ...alt, [index]: vorbelegungHinweise(data) }))
    } catch (error) {
      setHinweise(alt => ({ ...alt, [index]: [{ text: `Keine Vorbelegung: ${getAxiosErrorMessage(error)}`, warnung: true }] }))
    }
  }
  const zelle = (row: Record<string, unknown>, index: number, column: ScreenFieldDefinition) => {
    const plan = { ...column, key: `${field.key}-${index}-${column.key}`, label: `${column.label}, Zeile ${index + 1}`,
      readOnly: !editable || column.readOnly }
    if (column.type === 'lookup' && column.lookupEndpoint) {
      // Platzhalter im Suchweg aus der Zeile bzw. dem Partner: Chargen des Artikels, Kontrakte des Partners.
      const { weg, fehlt } = zeilenWeg(column.lookupEndpoint, row, formState?.values, bezug)
      const lookupPlan: RenderFieldPlan = { key: plan.key, label: plan.label, componentKind: 'lookup', dataPath: column.key,
        order: 0, required: Boolean(column.required), readOnly: Boolean(plan.readOnly), visible: true,
        placeholder: fehlt ?? column.placeholder ?? 'Suchbegriff oder Nummer', minSearchChars: column.minSearchChars ?? 2,
        suggestOnFocus: column.suggestOnFocus }
      return <LookupField field={lookupPlan} value={row[column.key]} lookupEndpoint={weg}
        onSelect={plan.readOnly ? undefined : (next) => {
          if (column.fillEndpoint) void waehleArtikel(index, column, next)
          else changeCell(index, column, next)
        }} />
    }
    return renderCell(plan, row[column.key], editable && !column.readOnly ? next => changeCell(index, column, next) : undefined)
  }
  return <fieldset className="col-span-full min-w-0 space-y-2" data-table-field={field.key}>
    <legend className="text-sm font-medium">{field.label}</legend>
    <div className="overflow-x-auto rounded border border-border bg-background">
      <table className="w-full text-sm" aria-label={field.label}>
        <thead className="bg-muted"><tr>{columns.map(column => <th key={column.key} scope="col" className="px-2 py-2 text-left font-medium">{column.label}</th>)}
          {field.tableEditing?.allowDelete ? <th scope="col"><span className="sr-only">Zeile entfernen</span></th> : null}</tr></thead>
        <tbody>{records.map((row, index) => [<tr key={index} className="border-t border-border">
          {columns.map(column => <td key={column.key} className={`${column.type === 'lookup' ? 'min-w-64' : 'min-w-28'} p-1 [&_label]:sr-only`}>
            {zelle(row, index, column)}
          </td>)}
          {field.tableEditing?.allowDelete ? <td className="p-1"><Button type="button" variant="ghost" disabled={!editable}
            aria-label={`Zeile ${index + 1} entfernen`} onClick={() => {
              if (!editable) return
              setHinweise({})
              onChange?.(records.filter((_, i) => i !== index))
            }}>Entfernen</Button></td> : null}
        </tr>, hinweise[index]?.length ? <tr key={`${index}-hinweis`} data-testid={`${field.key}-hinweis-${index}`}>
          <td colSpan={columns.length + (field.tableEditing?.allowDelete ? 1 : 0)} className="px-2 pb-2 text-xs">
            <ul className="flex flex-wrap gap-x-4 gap-y-1">{hinweise[index].map(h => <li key={h.text}
              className={h.warnung ? 'text-status-warning' : 'text-muted-foreground'}>{h.text}</li>)}</ul>
          </td></tr> : null])}</tbody>
      </table>
    </div>
    {!records.length ? <p className="text-sm text-muted-foreground">Noch keine Zeilen erfasst.</p> : null}
    {field.tableEditing?.allowAdd ? <Button type="button" variant="outline" disabled={!editable || records.length >= limit}
      onClick={() => editable && records.length < limit && onChange?.([...records, {}])}>Zeile hinzufügen</Button> : null}
    {field.helpText ? <p className="text-xs text-muted-foreground">{field.helpText}</p> : null}
  </fieldset>
}
