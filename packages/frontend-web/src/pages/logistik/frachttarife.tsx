import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** LO-09: Frachttarife der Spediteure anlegen und stornieren (Studio-Liste `logistik/frachttarife`). */
export default function Page(): JSX.Element {
  return (
    <NativeListPage screenId="logistik/frachttarife" testId="screen-logistik/frachttarife" />
  )
}
