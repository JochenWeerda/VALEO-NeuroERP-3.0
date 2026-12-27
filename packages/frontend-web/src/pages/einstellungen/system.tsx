import { NativeListPage } from '@/components/mask-builder/NativeListPage'
// NativeListPage fuehrt die Kommandowege der Kopfaktionen aus (Standardwaehrung festlegen, Kurse abrufen).
export default function Page(): JSX.Element {
  return <NativeListPage screenId="einstellungen/system" testId="screen-einstellungen-system" />
}
