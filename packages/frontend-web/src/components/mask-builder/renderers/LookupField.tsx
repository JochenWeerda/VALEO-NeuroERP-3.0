import { memo, useEffect, useRef, useState } from 'react'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { useLookupSearch } from '../hooks/useLookupSearch'
import type { RenderFieldPlan } from '../render-plan/types'
import type { LookupCreateAction } from '../runtime/types'

/**
 * Suchfeld fuer Bezuege (Partner, Artikel ...). Geschwindigkeit zuerst (Nutzervorgabe 02.12.2026): Pfeiltasten und
 * Enter waehlen ohne Maus, bisherige Treffer bleiben beim Weitertippen stehen. Mit ``create`` bietet das Feld die
 * Neuanlage an - als Knopf und im leeren Ergebnis.
 */
export const LookupField = memo(function LookupField({
  field,
  value,
  lookupEndpoint,
  performance,
  onSelect,
  create,
  selectedLabel,
  currentOnly = false,
}: {
  field: RenderFieldPlan
  value: unknown
  lookupEndpoint?: string
  performance?: {
    lookupMinChars?: number
    lookupResultLimit?: number
    lookupCacheTtlMs?: number
    lookupDebounceMs?: number
  }
  onSelect?: (_value: string, _item: { value: string; label: string }) => void
  /** Neuanlage mit Ruecksprung (z. B. neuer Kunde aus dem Beleg). */
  create?: LookupCreateAction
  /** Anzeige fuer einen von aussen gesetzten Wert (z. B. nach der Neuanlage), solange nichts anderes gewaehlt ist. */
  selectedLabel?: string
  /** Bei sensiblen Auswahlen nur Treffer des aktuellen Suchbegriffs anbieten. */
  currentOnly?: boolean
}): JSX.Element {
  const [query, setQuery] = useState('')
  const [picked, setPicked] = useState<{ value: string; label: string; endpoint?: string } | null>(null)
  const [aktiv, setAktiv] = useState(-1)
  const [fokus, setFokus] = useState(false)
  const displayValue = value == null || value === '' ? '' : String(value)
  const localClear = useRef<{ endpoint?: string } | null>(null)
  useEffect(() => {
    if (!(localClear.current && localClear.current.endpoint === lookupEndpoint && displayValue === '')) setQuery('')
    localClear.current = null
    setPicked(current => current?.value === displayValue && current.endpoint === lookupEndpoint ? current : null)
  }, [displayValue, lookupEndpoint])
  const minChars = field.minSearchChars ?? performance?.lookupMinChars ?? 2
  // Begrenzte Auswahl: ohne Eingabe die Vorschlaege laden (auch fuer die Bezeichnung eines gesetzten Werts).
  const vorschlagsliste = Boolean(field.suggestOnFocus) && !query.trim()
  const search = useLookupSearch({
    endpoint: lookupEndpoint,
    currentOnly,
    query,
    minChars: vorschlagsliste ? 0 : minChars,
    limit: performance?.lookupResultLimit ?? 25,
    cacheTtlMs: performance?.lookupCacheTtlMs ?? 900_000,
    debounceMs: performance?.lookupDebounceMs ?? 150,
    enabled: !field.readOnly && Boolean(lookupEndpoint),
  })
  // Liste nur mit Fokus, wenn das Feld ohne Eingabe vorschlaegt (Abladestellen) oder ohne Mindestzeichen sucht.
  const zeigen = vorschlagsliste ? fokus : query.trim().length >= minChars && (minChars > 0 || fokus)
  const treffer = zeigen ? (search.data ?? []) : []
  useEffect(() => { setAktiv(treffer.length > 0 ? 0 : -1) }, [search.data, treffer.length])

  const inputValue = field.readOnly
    ? displayValue
    : query.length > 0
      ? query
      : (picked?.label ?? (displayValue && selectedLabel ? selectedLabel
        // Nur aktuelle Treffer dieser Quelle - zurueckgehaltene einer frueheren Quelle (anderer Mandant) nie.
        : (search.isPlaceholderData ? undefined : search.data?.find(item => item.value === displayValue)?.label)
          ?? displayValue))
  const listId = `lookup-results-${field.key}`
  const keinTreffer = !field.readOnly && query.trim().length >= minChars && search.isSuccess && !search.isPlaceholderData
    && treffer.length === 0

  function waehle(item: { value: string; label: string }): void {
    setQuery('')
    setFokus(false)
    setPicked({ ...item, endpoint: lookupEndpoint })
    onSelect?.(item.value, item)
  }

  return (
    <div className="space-y-2" onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setFokus(false)
    }}>
      <Label htmlFor={field.key}>{field.label}</Label>
      <div className="flex items-center gap-2">
        <Input
          id={field.key}
          value={inputValue}
          placeholder={field.placeholder}
          readOnly={field.readOnly}
          aria-label={field.label}
          role={!field.readOnly ? 'combobox' : undefined}
          aria-expanded={!field.readOnly ? treffer.length > 0 : undefined}
          aria-autocomplete="list"
          onFocus={() => setFokus(true)}
          aria-controls={!field.readOnly ? listId : undefined}
          aria-activedescendant={aktiv >= 0 && treffer[aktiv] ? `${listId}-${aktiv}` : undefined}
          onKeyDown={(event) => {
            if (field.readOnly) return
            if (event.key === 'ArrowDown' && treffer.length > 0) {
              event.preventDefault()
              setAktiv(i => Math.min(i + 1, treffer.length - 1))
            } else if (event.key === 'ArrowUp' && treffer.length > 0) {
              event.preventDefault()
              setAktiv(i => Math.max(i - 1, 0))
            } else if (event.key === 'Enter' && aktiv >= 0 && treffer[aktiv]) {
              // Enter waehlt den markierten Treffer, statt das Formular abzuschicken.
              event.preventDefault()
              waehle(treffer[aktiv])
            } else if (event.key === 'Escape' && query) {
              event.preventDefault()
              setQuery('')
            }
          }}
          onChange={(event) => {
            if (field.readOnly) return
            setPicked(null)
            setQuery(event.target.value)
            if (displayValue && onSelect) {
              localClear.current = { endpoint: lookupEndpoint }
              onSelect('', { value: '', label: '' })
            }
          }}
        />
        {!field.readOnly && create ? (
          <Button type="button" variant="outline" size="sm" onClick={create.onCreate}
            className="shrink-0 whitespace-nowrap" data-testid={`lookup-create-${field.key}`}>
            {create.label}
          </Button>
        ) : null}
      </div>
      {!field.readOnly && query.length > 0 && query.trim().length < minChars ? (
        <p className="text-xs text-muted-foreground">
          Mindestens {minChars} Zeichen fuer die Suche eingeben.
        </p>
      ) : null}
      {currentOnly && zeigen && search.isPending && <p role="status">Suche läuft…</p>}
      {currentOnly && zeigen && search.isError && <p role="alert">Suche fehlgeschlagen. Bitte erneut suchen.</p>}
      {keinTreffer ? (
        <p className="text-xs text-muted-foreground" role="status" data-testid={`lookup-leer-${field.key}`}>
          Kein Treffer für „{query.trim()}“.{create ? ' Über den Knopf daneben neu anlegen.' : ''}
        </p>
      ) : null}
      {!field.readOnly && treffer.length > 0 ? (
        <ul
          id={listId}
          role="listbox"
          aria-label={`${field.label} Treffer`}
          className="max-h-56 overflow-y-auto rounded border border-border"
          data-testid={listId}
        >
          {treffer.map((item, index) => (
            <li key={item.value} role="none">
              <button
                type="button"
                role="option"
                id={`${listId}-${index}`}
                aria-selected={index === aktiv}
                className={`flex min-h-touch w-full items-center px-3 py-2 text-left text-sm hover:bg-accent${
                  index === aktiv ? ' bg-accent' : ''}`}
                onMouseEnter={() => setAktiv(index)}
                onClick={() => waehle(item)}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {field.helpText ? <p className="text-xs text-muted-foreground">{field.helpText}</p> : null}
    </div>
  )
})
