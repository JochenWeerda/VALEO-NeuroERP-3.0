import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'

/** Kundenanzeige am zweiten Bildschirm: ScreenDefinition pos/customer-display mit der Fachoberflaeche pos_workbench. */
export default function KundenanzeigePage(): JSX.Element {
  return <UniversalNativeCockpitPage screenId="pos/customer-display" testId="screen-pos/customer-display" />
}
