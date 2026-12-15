import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Protokollierte Katalogimporte aus der ScreenDefinition `einkauf/katalog-importlaeufe`; Aktionen und Spalten stehen in der Definition. */
export default function KatalogImportlaeufePage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalog-importlaeufe" testId="screen-einkauf/katalog-importlaeufe" />
}
