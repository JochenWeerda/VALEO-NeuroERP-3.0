import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** LO-09: Frachtklasse x Frachtgruppe x Versandart auf eine Frachttabelle (Studio-Liste). */
export default function Page(): JSX.Element {
  return (
    <NativeListPage screenId="logistik/frachttabellen-zuordnungen" testId="screen-logistik/frachttabellen-zuordnungen" />
  )
}
