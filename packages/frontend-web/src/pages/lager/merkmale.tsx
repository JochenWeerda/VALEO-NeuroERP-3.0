import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Typisierte Artikelmerkmale aus der ScreenDefinition `lager/merkmale`; Aktionen und Spalten stehen in der Definition. */
export default function ArtikelmerkmalePage(): JSX.Element {
  return <NativeListPage screenId="lager/merkmale" testId="screen-lager/merkmale" />
}
