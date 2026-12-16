import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Rechteanfragen an Rechteinhaber der Katalogquellen aus der ScreenDefinition `einkauf/katalog-rechteanfragen`. */
export default function KatalogRechteanfragenPage(): JSX.Element {
  return <NativeListPage screenId="einkauf/katalog-rechteanfragen" testId="screen-einkauf/katalog-rechteanfragen" />
}
