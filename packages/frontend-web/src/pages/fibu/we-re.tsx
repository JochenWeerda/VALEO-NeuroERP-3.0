import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Geliefert, nicht berechnet (Z2d): WE/RE-Positionen aus bestaetigten Streckenlieferungen. */
export default function Page(): JSX.Element {
  return (
    <NativeListPage screenId="fibu/we-re" testId="screen-fibu/we-re" />
  )
}
