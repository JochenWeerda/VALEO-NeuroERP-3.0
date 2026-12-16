import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Konfigurierte Katalogdateien (Herstellerkatalog-Framework) aus der ScreenDefinition `einkauf/katalog-dateiquellen`. */
export default function KatalogDateiquellenPage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalog-dateiquellen" testId="screen-einkauf/katalog-dateiquellen" />
}
