import { memo } from 'react'
import { LookupField } from './LookupField'
import { BezugsSuchfeld } from './BezugsSuchfeld'
import type { RenderFieldPlan, RenderPerformancePlan } from '../render-plan/types'
import { useLookupBindingContext } from '../runtime/LookupBindingContext'
import { useFormStateContext } from '../runtime/FormStateContext'
import { FieldRenderer } from './FieldRenderer'
import { getValue } from './render-utils'
import { fieldExtras } from '../render-plan/field-extras'
import { computeValue } from '../runtime/computed-fields'
import type { ScreenFieldDefinition } from '../schema'
import type { SttProvider } from '@/lib/voice/stt-provider'

function toScreenField(field: RenderFieldPlan): ScreenFieldDefinition {
  return {
    key: field.key,
    label: field.label,
    type: field.componentKind,
    fieldSize: field.fieldSize,
    required: field.required,
    readOnly: field.readOnly,
    placeholder: field.placeholder,
    helpText: field.helpText,
    options: field.options,
    dataSourceKey: field.dataSourceKey,
    minSearchChars: field.minSearchChars,
    renderHint: field.renderHint,
    currencyField: field.currencyField,
    ...fieldExtras(field),
    rowFields: field.rowFields,
    tableEditing: field.tableEditing,
    ...(field.fileContent !== undefined ? { fileContent: field.fileContent } : {}),
  }
}

const FastFieldItem = memo(function FastFieldItem({
  field,
  payload,
  performance,
  voiceEnabled,
  voiceProvider,
}: {
  field: RenderFieldPlan
  payload: Record<string, unknown>
  performance?: RenderPerformancePlan
  voiceEnabled?: boolean
  voiceProvider?: SttProvider | null
}): JSX.Element | null {
  const lookupBindings = useLookupBindingContext()
  const formState = useFormStateContext()
  if (!field.visible) return null

  // Rechnendes Feld: Vorschau aus den Operanden; der Server rechnet verbindlich.
  const value = field.computed ? computeValue(field.computed, (key) => getValue(payload, key)) : getValue(payload, field.dataPath)
  const unit = field.unitField ? String(getValue(payload, field.unitField) ?? '') || field.unit : field.unit
  const fieldErrors = (formState?.visibleFieldErrors ?? formState?.fieldErrors)?.[field.key] ?? []
  const hasBlockingError = fieldErrors.some((e) => e.severity === 'blocking')
  const isEditable = formState !== undefined && !field.readOnly
  const fieldSize = field.componentKind === 'table' ? 'full' : field.fieldSize

  function handleChange(newValue: unknown) {
    formState?.setValue(field.key, newValue)
  }

  if (field.componentKind === 'lookup') {
    const binding = lookupBindings[field.key]
    if (!binding && field.lookupEndpoint) {
      // Eigener Suchweg ohne Bindung der Seite (z. B. Abladestelle des Belegpartners).
      return <div data-meridian-field={field.key} data-field-size={fieldSize} data-field-group={field.group}>
        <BezugsSuchfeld field={toScreenField(field)} value={value} onChange={isEditable ? handleChange : undefined} />
      </div>
    }
    return (
      <div data-meridian-field={field.key} data-field-size={fieldSize} data-field-group={field.group}>
        <LookupField
          field={field}
          value={value}
          lookupEndpoint={binding?.lookupEndpoint}
          performance={performance}
          onSelect={isEditable ? (next) => handleChange(next) : undefined}
          create={isEditable ? binding?.create : undefined}
          selectedLabel={binding?.selectedLabel}
        />
        {fieldErrors.map((err) => (
          <p
            key={err.message}
            className={`text-xs ${hasBlockingError ? 'text-destructive' : 'text-status-warning'}`}
            role="alert"
            data-field-error={field.key}
          >
            {err.message}
          </p>
        ))}
      </div>
    )
  }

  return (
    <div data-meridian-field={field.key} data-field-size={fieldSize} data-field-group={field.group}
      className={field.componentKind === 'table' || fieldSize === 'full' ? 'col-span-full min-w-0' : undefined}>
      <FieldRenderer
        field={toScreenField(field)}
        value={value}
        currency={field.currencyField ? String(getValue(payload, field.currencyField) ?? '') : 'EUR'}
        unit={unit}
        onChange={isEditable ? handleChange : undefined}
        voiceEnabled={voiceEnabled}
        voiceProvider={voiceProvider}
      />
      {fieldErrors.map((err) => (
        <p
          key={err.message}
          className={`text-xs ${hasBlockingError ? 'text-destructive' : 'text-status-warning'}`}
          role="alert"
          data-field-error={field.key}
        >
          {err.message}
        </p>
      ))}
    </div>
  )
})

export const FastFormRenderer = memo(function FastFormRenderer({
  fieldKeys,
  fieldsByKey,
  payload,
  className,
  performance,
  voiceEnabled = true,
  voiceProvider,
}: {
  fieldKeys: string[]
  fieldsByKey: Record<string, RenderFieldPlan>
  payload: Record<string, unknown>
  className: string
  performance?: RenderPerformancePlan
  voiceEnabled?: boolean
  voiceProvider?: SttProvider | null
}): JSX.Element | null {
  const fields = fieldKeys.map((key) => fieldsByKey[key]).filter(Boolean)
  if (fields.length === 0) return null

  return (
    <div className={className}>
      {fields.map((field) => (
        <FastFieldItem
          key={field.key}
          field={field}
          payload={payload}
          performance={performance}
          voiceEnabled={voiceEnabled}
          voiceProvider={voiceProvider}
        />
      ))}
    </div>
  )
})
