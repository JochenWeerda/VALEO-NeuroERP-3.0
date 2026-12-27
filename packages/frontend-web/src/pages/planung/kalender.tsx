import { NativeListPage } from '@/components/mask-builder/NativeListPage'
// NativeListPage fuehrt die Kopfaktion "Neu projizieren" ueber ihren Kommandoweg aus.
export default function PlanungKalenderPage(): JSX.Element {
  return <NativeListPage screenId="planung/kalender" testId="planung-kalender" />
}
