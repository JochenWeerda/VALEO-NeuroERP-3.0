import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Datenquellen- und Lizenzregister aus der ScreenDefinition `einkauf/katalogquellen`; Aktionen und Spalten stehen in der Definition. */
export default function KatalogquellenPage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalogquellen" testId="screen-einkauf/katalogquellen" />
}
