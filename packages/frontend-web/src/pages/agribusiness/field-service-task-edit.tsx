import { useParams } from '@/app/routing/typed-router'
import { UniversalNativeDetailPage } from '@/components/mask-builder/UniversalNativeDetailPage'

/** Einsatzaufgabe bearbeiten: Objektmaske zur Aufgabe aus der Route. */
export default function FieldServiceTaskEditPage(): JSX.Element {
  const { taskId } = useParams<{ taskId?: string }>()
  return <UniversalNativeDetailPage screenId="agribusiness/field-service-tasks/neu" entityId={taskId} testId="screen-agribusiness/field-service-task-edit" />
}
