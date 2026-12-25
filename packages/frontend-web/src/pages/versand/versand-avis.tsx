import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/**
 * Versand-Avis aus der ScreenDefinition `versand/versand-avis` (LO-08, 25.12.2026): Avis anlegen (mit Lieferschein
 * und Tour verknuepft) und nach der Zustellung abgleichen laufen ueber die Maskenaktionen der Liste.
 */
export default function VersandAvisPage(): JSX.Element {
  return <NativeListPage screenId="versand/versand-avis" testId="screen-versand/versand-avis" />
}
