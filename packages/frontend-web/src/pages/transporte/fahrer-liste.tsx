import { NativeListPage } from '@/components/mask-builder/NativeListPage'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'
import { useParams } from '@/app/routing/typed-router'

export default function Page(): JSX.Element {
  const { id } = useParams<{ id?: string }>()
  if (id && id !== 'neu') {
    return <UniversalNativeDetailPage screenId="transporte/fahrer-detail" entityId={id} testId="transporte-fahrer-detail" />
  }
  return (
    <NativeListPage screenId="transporte/fahrer" testId="screen-transporte-fahrer-liste" />
  )
}
