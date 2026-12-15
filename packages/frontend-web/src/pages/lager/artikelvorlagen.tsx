import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Artikelvorlagen mit Varianten aus der ScreenDefinition `lager/artikelvorlagen`; Aktionen und Spalten stehen in der Definition. */
export default function ArtikelvorlagenPage(): JSX.Element {
  return <NativeListPage screenId="lager/artikelvorlagen" testId="screen-lager/artikelvorlagen" />
}
