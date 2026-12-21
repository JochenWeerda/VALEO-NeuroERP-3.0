import { useParams } from '@/app/routing/typed-router'
import { UniversalNativeCreatePage } from '@/components/mask-builder/UniversalNativeCreatePage'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'

/** Artikelstamm: Neuanlage (/artikel/neu) und Objektmaske (/artikel/{id}) aus derselben ScreenDefinition. */
export default function ArtikelStammPage(): JSX.Element {
  const { id } = useParams<{ id?: string }>()
  if (!id || id === 'neu') return <UniversalNativeCreatePage screenId="artikel/stamm" testId="screen-artikel/stamm/neu" />
  return <UniversalNativeDetailPage screenId="artikel/stamm" entityId={id} testId="screen-artikel/stamm" />
}
