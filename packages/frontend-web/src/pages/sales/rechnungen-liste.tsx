import { InvoiceControl } from '@/components/sales/InvoiceControl'
import { InvoiceRunAll } from '@/components/sales/InvoiceRunAll'
import { NativeListPage } from '@/components/mask-builder/NativeListPage'

/** Ausgangsrechnungen: Variante `sales-invoice` der Belegliste (DocFlow, config/mask_families/beleg-liste.json). */
export default function Page(): JSX.Element {
  return <>
    <div className="flex flex-wrap gap-2">
      <InvoiceControl />
      <InvoiceRunAll />
    </div>
    <NativeListPage screenId="beleg-liste/sales-invoice" testId="screen-beleg-liste/sales-invoice" />
  </>
}
