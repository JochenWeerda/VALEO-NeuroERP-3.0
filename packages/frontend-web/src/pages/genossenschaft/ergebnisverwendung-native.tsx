import { useParams } from '@/app/routing/typed-router'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'

/** Lauf der Ergebnisverwendung eines Geschaeftsjahres (ADR-087); die Kennung ist das Geschaeftsjahr. */
export default function ErgebnisverwendungNativePage(): JSX.Element {
  const { id } = useParams<{ id?: string }>()
  return (
    <UniversalNativeDetailPage screenId="genossenschaft/ergebnisverwendung" entityId={id}
      testId="screen-genossenschaft/ergebnisverwendung" />
  )
}
