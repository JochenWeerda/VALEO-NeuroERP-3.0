import { expect, it } from 'vitest'
import { resourceActionResult } from '@/components/mask-builder/runtime/resource-response-adapter'
import type { ScreenActionDefinition } from '@/components/mask-builder/schema'
import type { ActionRequest, ActionRuntimeOptions } from '@/components/mask-builder/runtime/ActionRuntime'

// Abnahme setup/firma (26.12.2026): die Meldung zeigte nur "Bearbeiten erfolgreich", die Zusammenfassung des Servers
// ("Für Rechnungen fehlt noch: ...") ging im Adapter verloren.
const action = { key: 'edit', method: 'POST', commandEndpoint: '/api/v1/mandant/firmenangaben/actions/pflegen',
  responseAdapter: 'resource.v1', forbiddenForAgents: true } as ScreenActionDefinition
const req = { actionKey: 'edit', mode: 'execute' } as ActionRequest
const opts = { screenId: 'setup/firma', entityId: 'current', isAgentCaller: false } as ActionRuntimeOptions

it('reicht die Zusammenfassung des Servers in die Erfolgsmeldung', () => {
  const ergebnis = resourceActionResult(action, req, opts, { id: 'current', summary: ' Firmenangaben gespeichert. Für Rechnungen fehlt noch: USt-IdNr. ' })
  expect(ergebnis.summary).toBe('Firmenangaben gespeichert. Für Rechnungen fehlt noch: USt-IdNr.')
})

it('nimmt nur Klartext begrenzter Laenge', () => {
  expect(resourceActionResult(action, req, opts, { id: 'current' }).summary).toBeUndefined()
  expect(resourceActionResult(action, req, opts, { id: 'current', summary: { html: '<b>x</b>' } }).summary).toBeUndefined()
  expect(resourceActionResult(action, req, opts, { id: 'current', summary: 'x'.repeat(501) }).summary).toBeUndefined()
})
