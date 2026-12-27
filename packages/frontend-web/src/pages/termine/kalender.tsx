import { NativeListPage } from '@/components/mask-builder/NativeListPage'
/** Termine: derselbe Planungskalender (eigene und autorisierte Teamtermine) - keine zweite Kalendermaske. */
export default function Page(): JSX.Element {
  return <NativeListPage screenId="planung/kalender" testId="screen-termine-kalender" />
}
