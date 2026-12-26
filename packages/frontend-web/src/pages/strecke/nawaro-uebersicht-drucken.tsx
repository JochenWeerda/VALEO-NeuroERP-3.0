import { NativeListPage } from '@/components/mask-builder/NativeListPage'
// NativeListPage, nicht das nackte Cockpit: nur sie fuehrt Kopfaktionen (Uebersicht drucken mit Erntejahr) aus.
export default function Page(): JSX.Element {
  return <NativeListPage screenId="strecke/nawaro-uebersicht-drucken" testId="strecke-nawaro-uebersicht-drucken" />
}
