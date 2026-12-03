import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Bike, Check, ChefHat, ClipboardCheck, PackageCheck, Send } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { errorMessage } from '@/api/errors'
import { ordersCancelCreate, useOrdersRetrieve } from '@/api/generated/orders/orders'
import { paymentsSimulateCreate } from '@/api/generated/payments/payments'
import { Button } from '@/components/ui/button'
import { Alert, Badge, Card, ErrorState, Spinner } from '@/components/ui/feedback'
import { cn } from '@/lib/cn'
import { formatDateTime, formatMoney } from '@/lib/format'
import { ORDER_STATUS } from './status'

const STEPS = [
  { status: 'pending', icon: Send },
  { status: 'accepted', icon: ClipboardCheck },
  { status: 'preparing', icon: ChefHat },
  { status: 'ready', icon: PackageCheck },
  { status: 'on_the_way', icon: Bike },
  { status: 'delivered', icon: Check },
] as const

/** Seguimiento de un pedido; se actualiza solo mientras siga en curso. */
export function OrderPage() {
  const id = Number(useParams().id)
  const client = useQueryClient()
  const order = useOrdersRetrieve(id, {
    query: {
      refetchInterval: (query) =>
        ['delivered', 'cancelled'].includes(query.state.data?.status ?? '') ? false : 10_000,
    },
  })
  const refresh = () => client.invalidateQueries()
  const cancel = useMutation({ mutationFn: () => ordersCancelCreate(id), onSettled: refresh })
  const simulate = useMutation({
    mutationFn: ({ checkout, succeeded }: { checkout: number; succeeded: boolean }) =>
      paymentsSimulateCreate(checkout, { succeeded }),
    onSettled: refresh,
  })

  if (order.isPending) return <Spinner />
  if (order.isError) return <ErrorState error={order.error} onRetry={() => void order.refetch()} />
  const data = order.data
  const status = data.status ?? 'pending'
  const reached = STEPS.findIndex((step) => step.status === status)
  const unpaid =
    data.payment_method !== 'cash' && data.payment_status === 'pending' && status !== 'cancelled'
  const failure = cancel.error ?? simulate.error

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <Link to="/cliente/pedidos" className="text-primary font-semibold">
        ← Mis pedidos
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">
          Pedido #{data.id} · {data.merchant_name}
        </h1>
        <Badge tone={ORDER_STATUS[status].tone}>{ORDER_STATUS[status].label}</Badge>
      </div>
      {failure && <Alert>{errorMessage(failure)}</Alert>}

      {status !== 'cancelled' && (
        <Card>
          <ol className="space-y-1">
            {STEPS.map(({ status: step, icon: Icon }, index) => (
              <li
                key={step}
                aria-current={index === reached ? 'step' : undefined}
                className={cn(
                  'flex items-center gap-3 py-1.5',
                  index > reached && 'text-muted opacity-60',
                )}
              >
                <span
                  className={cn(
                    'flex size-10 items-center justify-center rounded-full',
                    index <= reached ? 'bg-primary text-on-primary' : 'bg-primary-soft',
                    index === reached && 'motion-safe:animate-pulse',
                  )}
                >
                  <Icon aria-hidden className="size-5" />
                </span>
                <span className={cn(index === reached && 'font-bold')}>
                  {ORDER_STATUS[step].label}
                </span>
              </li>
            ))}
          </ol>
        </Card>
      )}

      {unpaid && (
        <Card className="space-y-3">
          <p className="font-semibold">Pago de prueba</p>
          <p className="text-muted text-sm">
            Todavía no hay pasarela real. Elige el resultado; no se cobra nada.
          </p>
          <div className="flex gap-2">
            <Button
              disabled={simulate.isPending}
              onClick={() => {
                simulate.mutate({ checkout: data.checkout, succeeded: true })
              }}
            >
              Aprobar pago
            </Button>
            <Button
              variant="outline"
              disabled={simulate.isPending}
              onClick={() => {
                simulate.mutate({ checkout: data.checkout, succeeded: false })
              }}
            >
              Rechazar pago
            </Button>
          </div>
        </Card>
      )}

      <Card className="space-y-3">
        <p className="text-muted text-sm">
          {formatDateTime(data.created_at)} · {data.delivery_label}, {data.delivery_address}
        </p>
        {data.courier && (
          <p className="text-sm">
            Repartidor: <strong>{data.courier.name}</strong> {data.courier.phone}
          </p>
        )}
        <ul className="space-y-1">
          {data.items.map((item) => (
            <li key={item.id} className="flex justify-between gap-3">
              <span>
                {item.quantity} × {item.product_name}
              </span>
              <span>{formatMoney(item.line_total)}</span>
            </li>
          ))}
        </ul>
        <p className="border-border flex justify-between border-t pt-2 text-sm">
          <span>Envío</span>
          <span>{formatMoney(data.delivery_fee)}</span>
        </p>
        <p className="flex justify-between text-lg font-bold">
          <span>Total</span>
          <span>{formatMoney(data.total)}</span>
        </p>
      </Card>

      {data.allowed_actions.includes('cancel') && (
        <Button
          variant="outline"
          disabled={cancel.isPending}
          onClick={() => {
            if (window.confirm('¿Cancelar este pedido?')) cancel.mutate()
          }}
        >
          Cancelar pedido
        </Button>
      )}
    </div>
  )
}
