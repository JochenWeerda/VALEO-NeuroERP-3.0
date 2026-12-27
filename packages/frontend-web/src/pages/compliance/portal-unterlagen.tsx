import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Zertifikate, Merkblaetter und Rundschreiben fuer alle Kunden ins Kundenportal stellen (27.12.2026). */
export default function Page(): JSX.Element {
  return (
    <NativeListPage screenId="compliance/portal-unterlagen" testId="screen-compliance/portal-unterlagen" />
  )
}
