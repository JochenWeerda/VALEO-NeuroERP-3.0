import { checkResourceAction, resourceActionResult, resourceActionPayload } from './resource-response-adapter'
import { identityBudgetInput } from './identity-budget-command-adapter'
import { isAxiosError } from 'axios'
import { useCallback, useRef, useState } from 'react'
import { apiClient } from '@/lib/api-client'
import type { ScreenActionDefinition } from '../schema'
import { prepareDocflowCommand, docflowCommandResult, docflowErrorResult } from './docflow-command-adapter'
import { prepareHarvestControl, harvestControlResult } from './harvest-control-command-adapter'
import {
  buildActionPolicy,
  checkActionPolicy,
  type ActionExecutionMode,
  type ActionRequest,
  type ActionResult,
  type ActionRuntimeOptions,
} from './ActionRuntime'

/**
 * Zeilenaktion auf einen Fachweg ohne Ergebnisumschlag (antwortet mit dem Datensatz): 2xx ist Erfolg, ausser der
 * Weg meldet ``success=false`` - dieselbe Regel wie ``useMaskRowCommands``, NativeListPage und die CLI. Ohne sie
 * meldete die Kundenakte "Aktion fehlgeschlagen", obwohl der Eingang gespeichert war, und lud nicht neu
 * (Abnahme Kundenerklaerungen 27.12.2026). Nur fuer die Ausfuehrung: ein Trockenlauf zaehlt nie als Erfolg.
 */
function zeilenErgebnis(req: ActionRequest, data: unknown): ActionResult {
  const umschlag = data && typeof data === 'object' ? data as Partial<ActionResult> : undefined
  if (typeof umschlag?.success === 'boolean') return data as ActionResult
  const text = typeof umschlag?.summary === 'string' ? umschlag.summary.trim() : ''
  return { actionKey: req.actionKey, mode: req.mode, success: true, summary: text && text.length <= 500 ? text : undefined }
}

export interface UseActionRuntimeResult {
  executeAction: (_req: ActionRequest) => Promise<ActionResult>
  loadingActionKey: string | null
  lastResult: ActionResult | null
}

/**
 * Executes mask actions with policy enforcement, duplicate-submit guard,
 * and support for dryRun/validate/propose/execute modes.
 *
 * Both Human UI (execute) and AI Agent (dryRun/validate/propose) use this.
 */
export function useActionRuntime(
  actions: ScreenActionDefinition[],
  opts: ActionRuntimeOptions,
): UseActionRuntimeResult {
  const [loadingActionKey, setLoadingActionKey] = useState<string | null>(null)
  const [lastResult, setLastResult] = useState<ActionResult | null>(null)
  const pendingRef = useRef(false)
  const intentRef = useRef<{ signature: string; key: string } | null>(null)

  const executeAction = useCallback(
    async (req: ActionRequest): Promise<ActionResult> => {
      if (pendingRef.current) {
        return { actionKey: req.actionKey, mode: req.mode, success: false, error: 'Aktion bereits aktiv.' }
      }

      const actionDef = actions.find((a) => a.key === req.actionKey)
      if (!actionDef) {
        return { actionKey: req.actionKey, mode: req.mode, success: false, error: `Unbekannte Aktion: ${req.actionKey}` }
      }

      const policy = buildActionPolicy(actionDef)

      const blocked = checkActionPolicy(policy, opts)
      if (blocked) {
        return { actionKey: req.actionKey, mode: req.mode, success: false, error: blocked }
      }

      if (actionDef.inputFlow) {
        return { actionKey: req.actionKey, mode: req.mode, success: false,
          error: 'Diese Aktion erfordert die Eingabe und Bestaetigung in der Maske.' }
      }

      if (actionDef.responseAdapter) {
        try { checkResourceAction(actionDef, req, opts) } catch {
          return { actionKey: req.actionKey, mode: req.mode, success: false, error: 'REST-Ressourcenaktion ist für diesen Aufruf gesperrt.' }
        }
      }

      // DocFlow exposes domain-command bodies, not the generic _mode envelope.
      // Until a versioned adapter is registered, a preview must never mutate a document.
      if (req.mode !== 'execute' && !actionDef.commandBinding && /^\/api\/v1\/docflow(?:\/|$)/.test(actionDef.commandEndpoint ?? '')) {
        return { actionKey: req.actionKey, mode: req.mode, success: false,
          error: 'DocFlow-Vorschau ist ohne passenden Command-Adapter gesperrt.' }
      }

      if (req.mode === 'execute' && !actionDef.commandBinding && /^\/api\/v1\/docflow(?:\/|$)/.test(actionDef.commandEndpoint ?? '')) {
        return { actionKey: req.actionKey, mode: req.mode, success: false, error: 'DocFlow-Command-Adapter fehlt.' }
      }

      if (!actionDef.commandEndpoint) {
        // No endpoint — stub result for actions not yet fully wired
        const result: ActionResult = {
          actionKey: req.actionKey,
          mode: req.mode,
          success: req.mode !== 'execute',
          summary: req.mode === 'execute'
            ? undefined
            : `[${req.mode}] Keine Endpunkt-Konfiguration für "${req.actionKey}".`,
          proposedChanges: req.mode !== 'execute' ? [] : undefined,
        }
        setLastResult(result)
        return result
      }

      pendingRef.current = true
      setLoadingActionKey(req.actionKey)

      try {
        if (actionDef.commandBinding) {
          const signature = JSON.stringify([opts.screenId, opts.entityId, req.actionKey,
            req.expectedVersion ?? opts.entityData?.version, req.payload ?? {}, req.auditReason ?? '', actionDef.commandBinding,
            actionDef.commandBinding.adapter === 'harvest.control.v1' ? opts.entityData : undefined])
          if (intentRef.current?.signature !== signature) {
            intentRef.current = { signature, key: crypto.randomUUID() }
          }
          const harvest = actionDef.commandBinding.adapter === 'harvest.control.v1'
          const prepared = harvest ? { ...prepareHarvestControl(actionDef, req, opts, req.idempotencyKey ?? intentRef.current.key), method: 'POST' as const }
            : prepareDocflowCommand(actionDef, req, opts, req.idempotencyKey ?? intentRef.current.key)
          const response = await apiClient.request<unknown>({ method: prepared.method, url: prepared.url, data: prepared.body })
          const result = harvest ? harvestControlResult(req, response.data) : docflowCommandResult(actionDef, req, opts, response.data)
          setLastResult(result)
          return result
        }
        const method = actionDef.method ?? 'POST'
        // Zeilenaktionen nennen ihr Ziel im Aufruf (req.entityId = Zeilenkennung); sonst gilt die Seite.
        const zeile = req.entityId !== undefined && req.entityId !== opts.entityId
        const ziel = zeile ? req.entityId : opts.entityId
        const endpoint = actionDef.commandEndpoint
          .replace('{entity_id}', actionDef.responseAdapter || zeile ? encodeURIComponent(ziel ?? '') : ziel ?? '')
          .replace('{screen_id}', opts.screenId)

        const expectedVersion = req.expectedVersion ?? opts.entityData?.version
        if (actionDef.requiresExpectedVersion && (!Number.isInteger(expectedVersion) || Number(expectedVersion) < 1)) {
          throw new Error('Die aktuelle Version fehlt. Bitte den Vorgang erneut laden.')
        }
        let intentKey = req.idempotencyKey
        if (actionDef.requiresIdempotencyKey) {
          const signature = JSON.stringify([opts.screenId, ziel, req.actionKey, expectedVersion, req.payload ?? {}, req.auditReason ?? ''])
          if (intentRef.current?.signature !== signature) intentRef.current = {signature, key: crypto.randomUUID()}
          intentKey = intentKey ?? intentRef.current.key
        }
        const body: Record<string, unknown> = {
          ...(actionDef.responseAdapter ? resourceActionPayload(actionDef, req.payload ?? {}) : identityBudgetInput(endpoint, req.payload ?? {})),
          ...((actionDef.requiresExpectedVersion || /^\/api\/v1\/studio\/entities\/studio_[a-z0-9_]+\/[^/]+\/actions\/(update|delete)$/.test(endpoint))
            && typeof expectedVersion === 'number' ? { expected_version: expectedVersion } : {}),
          ...(req.mode !== 'execute' ? { _mode: req.mode } : {}),
          ...(req.auditReason ? { _auditReason: req.auditReason } : {}),
          ...(intentKey ? { _idempotencyKey: intentKey } : {}),
        }

        const response = await apiClient.request<ActionResult>({
          method,
          url: endpoint,
          data: body,
        })

        const result: ActionResult = actionDef.responseAdapter
          ? resourceActionResult(actionDef, req, opts, response.data, response.httpStatus)
          : zeile && req.mode === 'execute' ? zeilenErgebnis(req, response.data) : response.data
        setLastResult(result)
        return result
      } catch (err) {
        if (actionDef.commandBinding) {
          const result = docflowErrorResult(req, err)
          setLastResult(result)
          return result
        }
        // ADR-088: Der Weg hat keinen Vorschauvertrag; der Server hat nichts ausgefuehrt.
        if (req.mode !== 'execute' && isAxiosError(err) && err.response?.status === 409 &&
          (err.response.data as { code?: unknown } | undefined)?.code === 'vorschau_nicht_unterstuetzt') {
          const result: ActionResult = { actionKey: req.actionKey, mode: req.mode, success: false, previewUnsupported: true,
            error: 'Für diese Aktion gibt es keine Vorschau.' }
          setLastResult(result)
          return result
        }
        const errorMessage = err instanceof Error ? err.message : 'Unbekannter Fehler'
        const result: ActionResult = { actionKey: req.actionKey, mode: req.mode, success: false, error: errorMessage }
        setLastResult(result)
        return result
      } finally {
        pendingRef.current = false
        setLoadingActionKey(null)
      }
    },
    [actions, opts],
  )

  return { executeAction, loadingActionKey, lastResult }
}

/** Convenience wrapper for human-triggered execute */
export function useHumanActionDispatch(
  actions: ScreenActionDefinition[],
  opts: Omit<ActionRuntimeOptions, 'isAgentCaller'>,
): UseActionRuntimeResult {
  return useActionRuntime(actions, { ...opts, isAgentCaller: false })
}

/** Wrapper for AI agent callers — enforces humanApprovalRequired checks */
export function useAgentActionDispatch(
  actions: ScreenActionDefinition[],
  opts: Omit<ActionRuntimeOptions, 'isAgentCaller'>,
): UseActionRuntimeResult {
  return useActionRuntime(actions, { ...opts, isAgentCaller: true })
}

export type { ActionExecutionMode, ActionRequest, ActionResult }
