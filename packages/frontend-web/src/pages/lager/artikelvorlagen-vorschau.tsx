import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Vorschau offener Vorlagenaenderungen aus der ScreenDefinition `lager/artikelvorlagen-vorschau`; Aktionen und Spalten stehen in der Definition. */
export default function ArtikelvorlagenVorschauPage(): JSX.Element {
  return <NativeListPage screenId="lager/artikelvorlagen-vorschau" testId="screen-lager/artikelvorlagen-vorschau" />
}
