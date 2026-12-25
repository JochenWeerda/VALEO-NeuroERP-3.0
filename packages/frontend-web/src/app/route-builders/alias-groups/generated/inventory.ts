import type { AliasGroupRouteEntry } from '@/app/route-builders/types'

export const entries: AliasGroupRouteEntry[] = [
  {
    "module": "@/pages/lager/bestandskorrektur",
    "path": "adjust"
  },
  {
    "module": "@/pages/inventory/epcis/index",
    "path": "epcis"
  }
]
