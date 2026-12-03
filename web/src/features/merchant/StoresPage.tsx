import { useMerchantStoresList } from '@/api/generated/merchant/merchant'
import { Hero } from '@/components/Hero'
import { Badge, Card, EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { APPROVAL_STATUS } from '@/features/orders/status'

export function StoresPage() {
  const stores = useMerchantStoresList()

  return (
    <div className="space-y-4">
      <Hero title="Mis comercios" subtitle="Lleva tu cocina a más mesas en Panamá." />
      {stores.isPending ? (
        <Spinner />
      ) : stores.isError ? (
        <ErrorState error={stores.error} onRetry={() => void stores.refetch()} />
      ) : stores.data.results.length === 0 ? (
        <EmptyState title="Aún no tienes comercios" />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {stores.data.results.map((store) => {
            const approval = APPROVAL_STATUS[store.approval_status]
            return (
              <li key={store.id}>
                <Card className="space-y-3">
                  <h2 className="font-semibold">{store.name}</h2>
                  <p className="text-muted text-sm">{store.address_line}</p>
                  <div className="flex gap-2">
                    <Badge tone={approval.tone}>{approval.label}</Badge>
                    <Badge tone={store.is_open ? 'success' : 'neutral'}>
                      {store.is_open ? 'Recibiendo pedidos' : 'Pausado'}
                    </Badge>
                  </div>
                </Card>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
