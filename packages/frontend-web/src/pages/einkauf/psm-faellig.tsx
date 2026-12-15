import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Arbeitsliste faelliger Pflanzenschutz-Fristen aus der ScreenDefinition `einkauf/psm-faellig`; Aktionen und Spalten stehen in der Definition. */
export default function PsmFaelligPage(): JSX.Element {
  return <NativeListPage screenId="einkauf/psm-faellig" testId="screen-einkauf/psm-faellig" />
}
