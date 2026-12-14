import type { AnchorHTMLAttributes } from 'react'
import { Link } from '@/app/routing/typed-router'

/** External catalogue destinations use browser navigation rather than SPA routes. */
export function isExternalLaunchpadPath(path: string): boolean {
  return /^https:\/\//i.test(path)
}

export function LaunchpadLink({ to, ...props }: AnchorHTMLAttributes<HTMLAnchorElement> & { to: string }): JSX.Element {
  return isExternalLaunchpadPath(to)
    ? <a {...props} href={to} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer" />
    : <Link {...props} to={to} />
}
