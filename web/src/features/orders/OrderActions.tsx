import { useMutation, useQueryClient } from '@tanstack/react-query'
import { errorMessage } from '@/api/errors'
import type { AllowedActionsEnum, Order } from '@/api/generated/model'
import {
  ordersAcceptCreate,
  ordersCancelCreate,
  ordersDeliverCreate,
  ordersPickUpCreate,
  ordersPrepareCreate,
  ordersReadyCreate,
} from '@/api/generated/orders/orders'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'

const ACTIONS: Record<AllowedActionsEnum, { label: string; run: (id: number) => Promise<Order> }> =
  {
    accept: { label: 'Aceptar', run: (id) => ordersAcceptCreate(id) },
    prepare: { label: 'Empezar a preparar', run: (id) => ordersPrepareCreate(id) },
    ready: { label: 'Marcar listo', run: (id) => ordersReadyCreate(id) },
    'pick-up': { label: 'Ya lo recogí', run: (id) => ordersPickUpCreate(id) },
    deliver: { label: 'Entregado', run: (id) => ordersDeliverCreate(id) },
    cancel: { label: 'Cancelar', run: (id) => ordersCancelCreate(id) },
  }

/** Botones de lo que el servidor permite hacer ahora con el pedido. */
export function OrderActions({ order }: { order: Order }) {
  const client = useQueryClient()
  const act = useMutation({
    mutationFn: (action: AllowedActionsEnum) => ACTIONS[action].run(order.id),
    // También tras un error: alguien más pudo cambiar el pedido
    onSettled: () => client.invalidateQueries(),
  })

  return (
    <div className="space-y-2">
      {act.isError && <Alert>{errorMessage(act.error)}</Alert>}
      <div className="flex flex-wrap gap-2">
        {order.allowed_actions.map((action) => (
          <Button
            key={action}
            variant={action === 'cancel' ? 'ghost' : 'primary'}
            aria-label={`${ACTIONS[action].label} pedido ${String(order.id)}`}
            disabled={act.isPending}
            onClick={() => {
              if (action !== 'cancel' || window.confirm('¿Cancelar este pedido?')) {
                act.mutate(action)
              }
            }}
          >
            {ACTIONS[action].label}
          </Button>
        ))}
      </div>
    </div>
  )
}
