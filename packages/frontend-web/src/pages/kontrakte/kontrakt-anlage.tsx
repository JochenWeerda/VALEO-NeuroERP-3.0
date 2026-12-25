import { UniversalNativeCreatePage } from '@/components/mask-builder/UniversalNativeCreatePage'

/** Kontrakt anlegen (KS-01): Anlage der nativen Kontraktmaske ueber POST /api/v1/kontrakte. */
export default function KontraktAnlagePage(): JSX.Element {
  return <UniversalNativeCreatePage screenId="agrar/kontrakte" testId="agrar-kontrakt-create" />
}
