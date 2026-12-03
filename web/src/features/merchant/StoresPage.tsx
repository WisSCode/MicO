import { useMutation, useQueryClient } from '@tanstack/react-query'
import { errorMessage } from '@/api/errors'
import {
  merchantStoresPartialUpdate,
  useMerchantStoresList,
} from '@/api/generated/merchant/merchant'
import { Hero } from '@/components/Hero'
import { Button } from '@/components/ui/button'
import { Alert, Badge, Card, EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { APPROVAL_STATUS } from '@/features/orders/status'
import { OrderBoard } from './OrderBoard'

export function StoresPage() {
  const client = useQueryClient()
  const stores = useMerchantStoresList()
  const toggle = useMutation({
    mutationFn: ({ id, is_open }: { id: number; is_open: boolean }) =>
      merchantStoresPartialUpdate(id, { is_open }),
    onSettled: () => client.invalidateQueries(),
  })

  return (
    <div className="space-y-5">
      <Hero title="Mis comercios" subtitle="Lleva tu cocina a más mesas en Panamá." />
      {toggle.isError && <Alert>{errorMessage(toggle.error)}</Alert>}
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
                <Card className="flex flex-wrap items-center justify-between gap-3">
                  <div className="space-y-2">
                    <h2 className="font-semibold">{store.name}</h2>
                    <div className="flex gap-2">
                      <Badge tone={approval.tone}>{approval.label}</Badge>
                      <Badge tone={store.is_open ? 'success' : 'neutral'}>
                        {store.is_open ? 'Recibiendo pedidos' : 'Pausado'}
                      </Badge>
                    </div>
                  </div>
                  <Button
                    variant={store.is_open ? 'outline' : 'primary'}
                    aria-label={`${store.is_open ? 'Pausar' : 'Abrir'} ${store.name}`}
                    disabled={toggle.isPending}
                    onClick={() => {
                      toggle.mutate({ id: store.id, is_open: !store.is_open })
                    }}
                  >
                    {store.is_open ? 'Pausar' : 'Abrir'}
                  </Button>
                </Card>
              </li>
            )
          })}
        </ul>
      )}
      <OrderBoard />
    </div>
  )
}
