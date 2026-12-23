import { render, screen } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { UniversalNativeCockpitPage } from '@/components/mask-builder/UniversalNativeCockpitPage'
import { FastTableRenderer } from '@/components/mask-builder/renderers/FastTableRenderer'
import type { ScreenDefinition } from '@/components/mask-builder/schema'
import fixture from '../../fixtures/complaint-studio.json'

const state = vi.hoisted(() => ({
  setTableQuery: vi.fn(),
  schema: {} as ScreenDefinition,
  params: new URLSearchParams(),
}))
vi.mock('@/app/routing/typed-router', async importOriginal => ({
  ...(await importOriginal<object>()),
  useSearchParams: () => [state.params, vi.fn()],
}))
vi.mock('@/lib/api/masks', () => ({ useScreenDefinition: () => ({ data: state.schema }) }))
vi.mock('@/components/mask-builder/UniversalMaskRenderer', () => ({
  UniversalMaskRenderer: () => <div>Central mask</div>,
}))
vi.mock('@/components/mask-builder/runtime/useUniversalMaskRuntime', () => ({
  useUniversalMaskRuntime: () => ({ plan: { ...state.schema, tablesByKey: { list: state.schema.tables?.[0] } },
    filteredTableRows: { list: [] },
    tableQueryStates: { list: { page: 3, pageSize: 50, filterPlan: { status: { op: 'eq', value: 'offen' } } } },
    setTableQuery: state.setTableQuery }),
}))

beforeEach(() => {
  vi.clearAllMocks()
  const d = structuredClone(fixture) as ScreenDefinition
  delete d.listExperience!.workflowResume
  d.listExperience!.urlFilters = [{ param: 'kunde', field: 'kunde_id', label: 'Kunde', labelParam: 'kunde_name' }]
  state.schema = d
  state.params = new URLSearchParams('kunde=K-17&kunde_name=Musterhof+eG')
})

it('uebernimmt den deklarierten Adressfilter einmal je Adresse und laesst fremde Filter stehen', () => {
  const { rerender } = render(<UniversalNativeCockpitPage screenId="test/list" />)
  expect(state.setTableQuery).toHaveBeenCalledTimes(1)
  expect(state.setTableQuery).toHaveBeenCalledWith('list', { page: 1, filterPlan: {
    status: { op: 'eq', value: 'offen' },
    kunde_id: { op: 'eq', value: 'K-17', label: 'Musterhof eG', fieldLabel: 'Kunde' },
  } })
  rerender(<UniversalNativeCockpitPage screenId="test/list" />)
  expect(state.setTableQuery).toHaveBeenCalledTimes(1)
})

it('ohne deklarierte Adressfilter fasst die Seite den Filterplan nicht an', () => {
  delete state.schema.listExperience!.urlFilters
  render(<UniversalNativeCockpitPage screenId="test/list" />)
  expect(state.setTableQuery).not.toHaveBeenCalled()
})

it('zeigt fuer einen Filter ohne Tabellenspalte die deklarierte Bezeichnung im Chip', () => {
  render(<FastTableRenderer
    table={{ key: 'list', label: 'OP', columns: [{ key: 'rechnungsnr', label: 'Rechnung' }], pageSize: 25 }}
    rows={[]}
    filterPlan={{ kunde_id: { op: 'eq', value: 'K-17', label: 'Musterhof eG', fieldLabel: 'Kunde' } }}
  />)
  const chip = screen.getByTestId('filter-chips')
  expect(chip).toHaveTextContent('Kunde:')
  expect(chip).toHaveTextContent('Musterhof eG')
})
