import { NativeListPage } from '@/components/mask-builder/NativeListPage'
import { UniversalNativeCreatePage } from '@/components/mask-builder/UniversalNativeCreatePage'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'
import { isStammCreationEntityId } from '@/components/mask-builder/StammNativeDetailRoute'
import { useLocation, useParams } from '@/app/routing/typed-router'

/** Fahrer: Liste, /transporte/fahrer/neu legt an (Fahrerstamm), /transporte/fahrer/:id zeigt und aendert. */
export default function Page(): JSX.Element {
  const { id } = useParams<{ id?: string }>()
  const { pathname } = useLocation()
  const anlage = /\/transporte\/fahrer\/(neu|new)\/?$/.test(pathname)
  if (anlage || (id != null && isStammCreationEntityId(id))) {
    return <UniversalNativeCreatePage screenId="transporte/fahrer-detail" testId="transporte-fahrer-detail-create" />
  }
  if (id) {
    return <UniversalNativeDetailPage screenId="transporte/fahrer-detail" entityId={id} testId="transporte-fahrer-detail" />
  }
  return (
    <NativeListPage screenId="transporte/fahrer" testId="screen-transporte-fahrer-liste" />
  )
}
