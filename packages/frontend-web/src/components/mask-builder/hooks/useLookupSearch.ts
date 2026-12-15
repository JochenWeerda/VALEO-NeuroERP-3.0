import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/api-client'

export interface LookupSearchResult {
  value: string
  label: string
}

export interface UseLookupSearchOptions {
  endpoint?: string
  query: string
  minChars?: number
  limit?: number
  cacheTtlMs?: number
  debounceMs?: number
  enabled?: boolean
  currentOnly?: boolean
}

function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value)

  useEffect(() => {
    const handle = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(handle)
  }, [value, delayMs])

  return debounced
}

export function useLookupSearch({
  endpoint,
  query,
  minChars = 2,
  limit = 25,
  cacheTtlMs = 900_000,
  debounceMs = 150,
  enabled = true,
  currentOnly = false,
}: UseLookupSearchOptions) {
  const debouncedQuery = useDebouncedValue(query.trim(), debounceMs)
  const term = currentOnly ? query.trim() : debouncedQuery
  const canSearch = enabled && term === debouncedQuery && Boolean(endpoint) && debouncedQuery.length >= minChars

  return useQuery({
    queryKey: ['mask-lookup', endpoint, term, limit],
    queryFn: async context => {
      if (!endpoint) return [] as LookupSearchResult[]
      const response = await apiClient.get<LookupSearchResult[] | { items: LookupSearchResult[] }>(endpoint, {
        params: { q: term, limit },
        ...(currentOnly ? { signal: context.signal } : {}),
      })
      const payload = response.data
      if (Array.isArray(payload)) return payload.slice(0, limit)
      return (payload.items ?? []).slice(0, limit)
    },
    enabled: canSearch,
    staleTime: cacheTtlMs,
    // Beim Weitertippen bleiben die bisherigen Treffer stehen, bis die neuen da sind (kein Flackern).
    placeholderData: currentOnly ? undefined : keepPreviousData,
  })
}
