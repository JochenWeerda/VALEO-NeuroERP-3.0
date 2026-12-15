import { useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { resolveRowRoute } from '@/components/mask-builder/renderers/row-identity'
import { seg, useMaskRowCommands } from '@/components/mask-builder/runtime/useMaskRowCommands'
import { apiClient } from '@/lib/api-client'
import { useToast } from '@/hooks/use-toast'

const SCREEN_ID = 'crm/mail-arbeitsplatz'

/** Zuordnung einer Nachricht; der Fachweg verlangt den Grund im Feld ``reason``. ``null`` bricht ab. */
function zuordnung(_key: string, row: Record<string, unknown>): Record<string, unknown> | null {
  const contactId = window.prompt('Kontakt-ID:', String(row.contact_id ?? ''))?.trim() || null
  const documentRef = window.prompt('Belegreferenz:', String(row.document_ref ?? ''))?.trim() || null
  const documentRoute = window.prompt('Belegroute:', String(row.document_route ?? ''))?.trim() || null
  const reason = window.prompt('Zuordnungsgrund (Audit):')?.trim()
  if (!reason || reason.length < 5) return null
  return { contact_id: contactId, document_ref: documentRef, document_route: documentRoute, reason }
}

/**
 * Rollenpostfach: Zeilenaktionen ueber die Wege der ScreenDefinition (dieselben ruft die CLI), je Nachricht
 * hoechstens ein laufender Auftrag. Der Zugriff auf das konkrete Rollenpostfach prueft die API.
 */
export default function MailArbeitsplatzPage(): JSX.Element {
  const queryClient = useQueryClient(); const { toast } = useToast()
  const entwurfLaeuft = useRef(false)
  const zuordnen = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: { assign: row => `/api/v1/mail-workspace/${seg(row.id)}/assign` },
    payload: zuordnung,
    reasonPrompt: false,
    successTitle: 'Nachricht zugeordnet',
  })
  const maskenkommando = useMaskRowCommands({
    screenId: SCREEN_ID,
    commands: {
      queue: row => `/api/v1/mail-workspace/${seg(row.id)}/actions/queue`,
      transfer: row => `/api/v1/mail-workspace/attachments/${seg(row.id)}/actions/transfer`,
    },
    reasonPrompt: 'Grund (Audit):',
    successTitle: 'Mail-Arbeitsplatz aktualisiert',
  })

  async function neueMail(): Promise<void> {
    if (entwurfLaeuft.current) return
    const role = window.prompt('Rollenpostfach:')?.trim(); const recipient = window.prompt('Empfaenger:')?.trim()
    const subject = window.prompt('Betreff:')?.trim(); const body = window.prompt('Nachricht:') ?? ''
    const reason = window.prompt('Grund (Audit):')?.trim()
    if (!role || !recipient || !subject || !reason || reason.length < 5) return
    entwurfLaeuft.current = true
    try {
      await apiClient.post('/api/v1/mail-workspace/drafts', { role_key: role, to_addresses: [recipient], subject, body_text: body, reason })
      await queryClient.invalidateQueries({ queryKey: [SCREEN_ID] }); toast({ title: 'Entwurf angelegt' })
    } catch (error) {
      toast({ title: 'Entwurf fehlgeschlagen', description: error instanceof Error ? error.message : 'Unbekannter Fehler', variant: 'destructive' })
    } finally {
      entwurfLaeuft.current = false
    }
  }

  async function handleAction(actionKey: string, row: Record<string, unknown>): Promise<void> {
    if (actionKey === 'open_document') {
      const route = resolveRowRoute('{document_route}', row)
      if (route) window.location.assign(route)
      return
    }
    if (actionKey === 'draft') { await neueMail(); return }
    if (actionKey === 'assign') { await zuordnen(actionKey, row); return }
    await maskenkommando(actionKey, row)
  }
  return <UniversalNativeCockpitPage screenId={SCREEN_ID} testId="mail-arbeitsplatz" onAction={(key, row) => { void handleAction(key, row) }} />
}
