import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Dauerauftraege aus der ScreenDefinition `verkauf/dauerauftraege-liste`; die Zeile oeffnet `verkauf/dauerauftraege/:id`. */
export default function DauerauftraegeListePage(): JSX.Element {
  return <NativeListPage screenId="verkauf/dauerauftraege-liste" testId="screen-verkauf/dauerauftraege-liste" />
}
