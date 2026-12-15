import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Pflanzenschutz-Fristen je BVL-Kennnummer aus der ScreenDefinition `einkauf/psm-fristen`; Aktionen und Spalten stehen in der Definition. */
export default function PsmFristenPage(): JSX.Element {
  return <NativeListPage screenId="einkauf/psm-fristen" testId="screen-einkauf/psm-fristen" />
}
