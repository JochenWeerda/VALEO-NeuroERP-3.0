import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Ein- und Ausgaenge von Saatgut nach SaatAufzV aus der ScreenDefinition `agrar/saatgut/aufzeichnungen`. */
export default function SaatgutAufzeichnungenPage(): JSX.Element {
  return <NativeListPage screenId="agrar/saatgut/aufzeichnungen" testId="screen-agrar/saatgut/aufzeichnungen" />
}
