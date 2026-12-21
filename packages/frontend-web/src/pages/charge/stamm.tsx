import { useParams } from '@/app/routing/typed-router'
import { NativeListPage } from '@/components/mask-builder/NativeListPage'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'

/** Kontroll-Worklist `charge/stamm`; mit ID (/charge/stamm/{id}) die Objektmaske `lager/charge`. */
export default function ChargeStamm(): JSX.Element {
  const { id } = useParams<{ id?: string }>()
  if (id) return <UniversalNativeDetailPage screenId="lager/charge" entityId={id} testId="screen-lager/charge" />
  return <NativeListPage screenId="charge/stamm" testId="screen-charge/stamm" />
}
