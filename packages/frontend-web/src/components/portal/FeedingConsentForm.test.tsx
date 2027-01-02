// @vitest-environment jsdom
import { fireEvent, render, screen, cleanup } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { FeedingConsentForm } from './FeedingConsentForm'

afterEach(cleanup)
const props = () => ({ contextKey: 'a', advisorId: 'rep', advisorName: 'Beratung',
  onGrant: vi.fn().mockResolvedValue({ mandate_id: 'm', mandate_version: 1, advisor_id: 'rep',
    purpose: 'feeding_advice', status: 'active', permissions: ['rations.read'], valid_until: null }), onRevoke: vi.fn().mockResolvedValue(undefined) })

it('clears consent on identity change and requires renewed confirmation', () => {
  const p = props()
  const view = render(<FeedingConsentForm {...p} />)
  fireEvent.click(screen.getByLabelText('Rationen einsehen'))
  fireEvent.click(screen.getByLabelText(/Ich bestätige/))
  fireEvent.change(screen.getByRole('combobox'), { target: { value: '30' } })
  expect((screen.getByLabelText(/Ich bestätige/) as HTMLInputElement).checked).toBe(false)
  view.rerender(<FeedingConsentForm {...p} contextKey="b" />)
  expect((screen.getByLabelText('Rationen einsehen') as HTMLInputElement).checked).toBe(false)
  expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true)
})

it('only sends explicit choices', async () => {
  const p = props()
  render(<FeedingConsentForm {...p} />)
  fireEvent.click(screen.getByLabelText('Rationen einsehen'))
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'unlimited' } })
  fireEvent.click(screen.getByLabelText(/Ich bestätige/))
  fireEvent.click(screen.getByRole('button'))
  await screen.findByText('Änderung bestätigt.')
  expect(p.onGrant).toHaveBeenCalledWith({ advisor_id: 'rep', purpose: 'feeding_advice',
    permissions: ['rations.read'], confirmed: true, valid_until: null })
})

it('binds withdrawal to the displayed revision', async () => {
  const p = props()
  p.onRevoke.mockRejectedValueOnce(new Error('conflict'))
  render(<FeedingConsentForm {...p} active={{ id: 'm', version: 3, labels: ['Lesen'], validity: '30 Tage' }} />)
  fireEvent.click(screen.getByLabelText(/Ich möchte/))
  fireEvent.click(screen.getByRole('button'))
  await screen.findByRole('alert')
  expect(p.onRevoke).toHaveBeenCalledWith('m', 3)
  expect(p.onGrant).not.toHaveBeenCalled()
})

it('removes dependent permissions when calculation is withdrawn', () => {
  render(<FeedingConsentForm {...props()} />)
  const box = (name: string) => screen.getByLabelText(name) as HTMLInputElement
  fireEvent.click(box('Rationen einsehen'))
  fireEvent.click(box('Rationen berechnen'))
  for (const label of ['Entwürfe speichern', 'KI-Beratung nutzen']) {
    fireEvent.click(box(label))
    expect(box(label).checked).toBe(true)
  }
  fireEvent.click(box('Rationen berechnen'))
  for (const label of ['Entwürfe speichern', 'KI-Beratung nutzen']) {
    expect(box(label).checked).toBe(false)
    expect(box(label).disabled).toBe(true)
  }
  expect(box('Rationen einsehen').checked).toBe(true)
})

it('does not transfer a confirmed selection to another advisor', () => {
  const p = props()
  const view = render(<FeedingConsentForm {...p} />)
  fireEvent.click(screen.getByLabelText('Rationen einsehen'))
  fireEvent.change(screen.getByRole('combobox'), { target: { value: '90' } })
  fireEvent.click(screen.getByLabelText(/Ich bestätige/))
  expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(false)
  view.rerender(<FeedingConsentForm {...p} advisorId="second" advisorName="Andere Beratung" />)
  expect((screen.getByLabelText(/Ich bestätige/) as HTMLInputElement).checked).toBe(false)
  expect((screen.getByRole('combobox') as HTMLSelectElement).value).toBe('')
  fireEvent.click(screen.getByRole('button'))
  expect(p.onGrant).not.toHaveBeenCalled()
})

it('does not confirm an empty response', async () => {
  const p = props()
  p.onGrant.mockResolvedValueOnce(undefined)
  render(<FeedingConsentForm {...p} />)
  fireEvent.click(screen.getByLabelText('Rationen einsehen'))
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'unlimited' } })
  fireEvent.click(screen.getByLabelText(/Ich bestätige/))
  fireEvent.click(screen.getByRole('button'))
  await screen.findByRole('alert')
  expect(screen.queryByText('Änderung bestätigt.')).toBeNull()
})

it.each([3, 4])('checks the returned withdrawal revision %i', async version => {
  const p = props()
  p.onRevoke.mockResolvedValueOnce({ mandate_id: 'm', mandate_version: version,
    advisor_id: 'rep', purpose: 'feeding_advice', status: 'revoked' })
  render(<FeedingConsentForm {...p} active={{ id: 'm', version: 3, labels: ['Lesen'], validity: '30 Tage' }} />)
  fireEvent.click(screen.getByLabelText(/Ich möchte/))
  fireEvent.click(screen.getByRole('button'))
  if (version === 4) await screen.findByText('Änderung bestätigt.')
  else await screen.findByRole('alert')
})
