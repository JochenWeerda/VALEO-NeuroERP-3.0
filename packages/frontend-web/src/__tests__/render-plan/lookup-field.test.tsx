import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { LookupField } from '@/components/mask-builder/renderers/LookupField'
import { apiClient } from '@/lib/api-client'
import type { RenderFieldPlan } from '@/components/mask-builder/render-plan/types'

const field: RenderFieldPlan = {
  key: 'hersteller',
  label: 'Hersteller',
  componentKind: 'lookup',
  dataPath: 'hersteller',
  order: 0,
  required: false,
  readOnly: false,
  visible: true,
  minSearchChars: 2,
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('LookupField', () => {
  it('shows min-char hint before search threshold', async () => {
    const user = userEvent.setup()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })

    render(
      <QueryClientProvider client={client}>
        <LookupField
          field={field}
          value=""
          lookupEndpoint="/api/v1/lookup/hersteller"
          performance={{ lookupMinChars: 2, lookupResultLimit: 25, lookupDebounceMs: 50 }}
        />
      </QueryClientProvider>,
    )

    await user.type(screen.getByLabelText('Hersteller'), 'a')
    expect(screen.getByText(/Mindestens 2 Zeichen/i)).toBeInTheDocument()
  })

  it('renders read-only lookup without search UI', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <LookupField field={{ ...field, readOnly: true }} value="ABC GmbH" />
      </QueryClientProvider>,
    )
    expect(screen.getByDisplayValue('ABC GmbH')).toBeInTheDocument()
    expect(screen.queryByText(/Mindestens 2 Zeichen/i)).not.toBeInTheDocument()
  })

  it('schreibt den gewaehlten Treffer in die Maske', async () => {
    const user = userEvent.setup()
    const onSelect = vi.fn()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: [{ value: 'H1', label: 'Hansen GmbH' }],
    } as never)

    render(
      <QueryClientProvider client={client}>
        <LookupField
          field={field}
          value=""
          lookupEndpoint="/api/v1/lookup/hersteller"
          performance={{ lookupMinChars: 2, lookupResultLimit: 25, lookupDebounceMs: 10 }}
          onSelect={onSelect}
        />
      </QueryClientProvider>,
    )

    await user.type(screen.getByLabelText('Hersteller'), 'ha')
    const option = await screen.findByRole('option', { name: 'Hansen GmbH' })
    expect(option.className).toContain('min-h-touch')
    await user.click(option)
    expect(onSelect).toHaveBeenCalledWith('H1', { value: 'H1', label: 'Hansen GmbH' })
    expect(screen.getByDisplayValue('Hansen GmbH')).toBeInTheDocument()
  })

  it('waehlt per Pfeiltaste und Enter, ohne das Formular abzuschicken', async () => {
    const user = userEvent.setup()
    const onSelect = vi.fn()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: [{ value: 'H1', label: 'Hansen GmbH' }, { value: 'H2', label: 'Hansen KG' }],
    } as never)
    const onSubmit = vi.fn((event: { preventDefault: () => void }) => event.preventDefault())
    render(
      <QueryClientProvider client={client}>
        <form onSubmit={onSubmit}>
          <LookupField field={field} value="" lookupEndpoint="/api/v1/lookup/hersteller"
            performance={{ lookupMinChars: 2, lookupResultLimit: 25, lookupDebounceMs: 10 }} onSelect={onSelect} />
        </form>
      </QueryClientProvider>,
    )
    await user.type(screen.getByLabelText('Hersteller'), 'ha')
    await screen.findByRole('option', { name: 'Hansen KG' })
    await user.keyboard('{ArrowDown}{Enter}')
    expect(onSelect).toHaveBeenCalledWith('H2', { value: 'H2', label: 'Hansen KG' })
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('bietet ohne Treffer die Neuanlage an', async () => {
    const user = userEvent.setup()
    const onCreate = vi.fn()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    vi.spyOn(apiClient, 'get').mockResolvedValue({ data: [] } as never)
    render(
      <QueryClientProvider client={client}>
        <LookupField field={field} value="" lookupEndpoint="/api/v1/lookup/hersteller"
          performance={{ lookupMinChars: 2, lookupResultLimit: 25, lookupDebounceMs: 10 }}
          onSelect={vi.fn()} create={{ label: 'Neuen Kunden anlegen', onCreate }} />
      </QueryClientProvider>,
    )
    await user.type(screen.getByLabelText('Hersteller'), 'zz')
    expect(await screen.findByText(/Kein Treffer für/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Neuen Kunden anlegen' }))
    expect(onCreate).toHaveBeenCalledOnce()
  })

  it('zeigt fuer einen von aussen gesetzten Wert die Bezeichnung', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <LookupField field={field} value="cu-9" selectedLabel="Müller KG" onSelect={vi.fn()} />
      </QueryClientProvider>,
    )
    expect(screen.getByLabelText('Hersteller')).toHaveValue('Müller KG')
  })
})
