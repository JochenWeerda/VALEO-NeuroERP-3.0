import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Preisvorschau der Lieferantenpreislisten aus der ScreenDefinition `einkauf/katalog-lieferantenpreise`. */
export default function KatalogLieferantenpreisePage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalog-lieferantenpreise" testId="screen-einkauf/katalog-lieferantenpreise" />
}
