import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Lizenz- und Nachbaugebuehren je Sorte und Wirtschaftsjahr aus der ScreenDefinition `einkauf/katalog-sortengebuehren`. */
export default function KatalogSortengebuehrenPage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalog-sortengebuehren" testId="screen-einkauf/katalog-sortengebuehren" />
}
