import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'

/** Firmenangaben des Mandanten: ein Objekt je Mandant (``/api/v1/mandant/firmenangaben``), daher ``current``. */
export default function Page(): JSX.Element {
  return <UniversalNativeDetailPage screenId="setup/firma" entityId="current" testId="setup-firma" />
}
