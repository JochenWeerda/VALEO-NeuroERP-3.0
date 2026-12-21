import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { useScreenDefinition } from '@/lib/api/masks'
import { useScreenPermissions } from '@/components/mask-builder/runtime/screen-permissions'

/** Kasse: ScreenDefinition pos/terminal mit der Fachoberflaeche pos_workbench. */
export default function KassePage(): JSX.Element {
  const schema = useScreenDefinition('pos/terminal')
  const permissions = useScreenPermissions(schema.data)
  return (
    <UniversalNativeCockpitPage screenId="pos/terminal" testId="screen-pos/terminal" permissions={permissions} />
  )
}
