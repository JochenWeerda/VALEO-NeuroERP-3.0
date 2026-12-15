import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Katalogeintraege (Referenzdaten externer Quellen) aus der ScreenDefinition `einkauf/katalog-eintraege`; Aktionen und Spalten stehen in der Definition. */
export default function KatalogEintraegePage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalog-eintraege" testId="screen-einkauf/katalog-eintraege" />
}
