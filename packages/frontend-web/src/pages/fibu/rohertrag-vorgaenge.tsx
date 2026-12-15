import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Rohertrag je Vorgang (Z2d-4): erwartet, vorlaeufig, endgueltig je Streckenvorgang. */
export default function Page(): JSX.Element {
  return (
    <NativeListPage screenId="fibu/rohertrag-vorgaenge" testId="screen-fibu/rohertrag-vorgaenge" />
  )
}
