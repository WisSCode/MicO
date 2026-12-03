import type { Order, OrderStatusEnum } from '@/api/generated/model'
import { useOrdersList } from '@/api/generated/orders/orders'
import { Badge, Card, ErrorState, Spinner } from '@/components/ui/feedback'
import { OrderActions } from '@/features/orders/OrderActions'
import { ORDER_STATUS } from '@/features/orders/status'
import { formatDateTime, formatMoney } from '@/lib/format'

const COLUMNS: { title: string; statuses: OrderStatusEnum[] }[] = [
  { title: 'Nuevos', statuses: ['pending'] },
  { title: 'En cocina', statuses: ['accepted', 'preparing'] },
  { title: 'Listos y en camino', statuses: ['ready', 'on_the_way'] },
]

function Ticket({ order }: { order: Order }) {
  const status = order.status ?? 'pending'
  return (
    <Card className="animate-rise space-y-3 motion-reduce:animate-none">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="font-bold">
            #{order.id} · {order.customer_name}
          </h3>
          <p className="text-muted text-xs">
            {order.merchant_name} · {formatDateTime(order.created_at)}
          </p>
        </div>
        <Badge tone={ORDER_STATUS[status].tone}>{ORDER_STATUS[status].label}</Badge>
      </div>
      <ul className="text-sm">
        {order.items.map((item) => (
          <li key={item.id}>
            <strong>{item.quantity}×</strong> {item.product_name}
            <span className="text-muted">
              {[...item.options.map((option) => option.name), item.notes]
                .filter(Boolean)
                .map((detail) => ` · ${detail ?? ''}`)
                .join('')}
            </span>
          </li>
        ))}
      </ul>
      {order.notes && <p className="bg-warning-soft rounded-control p-2 text-sm">{order.notes}</p>}
      <p className="flex justify-between text-sm font-semibold">
        <span>{order.courier ? `Reparte ${order.courier.name}` : 'Sin repartidor aún'}</span>
        <span>{formatMoney(order.total)}</span>
      </p>
      {order.payment_method !== 'cash' && order.payment_status === 'pending' && (
        <Badge tone="warning">Esperando el pago</Badge>
      )}
      <OrderActions order={order} />
    </Card>
  )
}

/** Pedidos en curso agrupados por etapa; se consultan cada 10 s. */
export function OrderBoard() {
  const orders = useOrdersList(
    { active: true, page_size: 100 },
    { query: { refetchInterval: 10_000 } },
  )

  if (orders.isPending) return <Spinner />
  if (orders.isError) {
    return <ErrorState error={orders.error} onRetry={() => void orders.refetch()} />
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-3">
      {COLUMNS.map((column) => {
        const list = orders.data.results.filter((order) =>
          column.statuses.includes(order.status ?? 'pending'),
        )
        return (
          <section key={column.title} className="bg-primary-soft/50 rounded-card space-y-3 p-3">
            <h2 className="flex items-center justify-between font-bold">
              {column.title}
              <Badge key={list.length} className="animate-pop motion-reduce:animate-none">
                {list.length}
              </Badge>
            </h2>
            {list.length === 0 && (
              <p className="text-muted py-6 text-center text-sm">Sin pedidos</p>
            )}
            {list.map((order) => (
              <Ticket key={order.id} order={order} />
            ))}
          </section>
        )
      })}
    </div>
  )
}
