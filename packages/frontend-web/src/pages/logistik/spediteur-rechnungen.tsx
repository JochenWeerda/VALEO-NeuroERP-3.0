import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** LO-10: Spediteur-Eingangsrechnungen je Tour (Studio-Liste `logistik/spediteur-rechnungen`). */
export default function Page(): JSX.Element {
  return (
    <NativeListPage screenId="logistik/spediteur-rechnungen" testId="screen-logistik/spediteur-rechnungen" />
  )
}
