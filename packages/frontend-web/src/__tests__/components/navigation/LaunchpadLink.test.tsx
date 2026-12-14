import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { LaunchpadLink } from '@/components/navigation/LaunchpadLink'

vi.mock('@/app/routing/typed-router', () => ({ Link: ({ to, ...props }: { to: string }) => <a href={to} data-testid="internal-link" {...props} /> }))

describe('LaunchpadLink', () => {
  it('opens the information map externally without exposing the opener or referrer', () => {
    render(<LaunchpadLink to="https://www.google.com/maps/d/viewer?mid=test">Info-Karte</LaunchpadLink>)
    const link = screen.getByRole('link', { name: 'Info-Karte' })
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noopener noreferrer')
    expect(link.getAttribute('referrerpolicy')).toBe('no-referrer')
    expect(screen.queryByTestId('internal-link')).toBeNull()
  })

  it('keeps internal navigation in the application router', () => {
    render(<LaunchpadLink to="/crm/kunden-karte">Kundenkarte</LaunchpadLink>)
    expect(screen.getByTestId('internal-link').getAttribute('href')).toBe('/crm/kunden-karte')
  })
})
