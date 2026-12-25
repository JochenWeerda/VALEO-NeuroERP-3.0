import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** PM-08: Mahlbuchung - Rohwarencharge vermahlen, Erzeugnisse mit Ausbeute und Verpackung buchen (Studio-Liste). */
export default function Page(): JSX.Element {
  return <NativeListPage screenId="produktion/mahlbuchung" testId="screen-produktion/mahlbuchung" />
}
