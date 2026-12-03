import { useState } from 'react'
import { Link } from 'react-router'
import { useOrdersList } from '@/api/generated/orders/orders'
import { Pagination } from '@/components/Pagination'
import { Badge, Card, EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { formatDateTime, formatMoney } from '@/lib/format'
import { useSessionStore } from '@/session/store'
import { ORDER_STATUS } from './status'

/** Pedidos propios según el rol; el servidor decide cuáles puede ver cada quien. */
export function OrdersPage() {
  const role = useSessionStore((state) => state.user?.role)
  const [page, setPage] = useState(1)
  const orders = useOrdersList({ page })

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Pedidos</h1>
      {orders.isPending ? (
        <Spinner />
      ) : orders.isError ? (
        <ErrorState error={orders.error} onRetry={() => void orders.refetch()} />
      ) : orders.data.results.length === 0 ? (
        <EmptyState title="Todavía no hay pedidos" />
      ) : (
        <>
          <ul className="space-y-3">
            {orders.data.results.map((order) => {
              const status = ORDER_STATUS[order.status ?? 'pending']
              return (
                <li key={order.id}>
                  <Card className="relative flex flex-wrap items-center justify-between gap-3 transition hover:shadow-xl">
                    <div>
                      <h2 className="font-semibold">
                        {role === 'customer' ? (
                          // El enlace cubre toda la tarjeta
                          <Link
                            to={`/cliente/pedidos/${String(order.id)}`}
                            className="after:absolute after:inset-0"
                          >
                            #{order.id} · {order.merchant_name}
                          </Link>
                        ) : (
                          `#${String(order.id)} · ${role === 'merchant' ? order.customer_name : order.merchant_name}`
                        )}
                      </h2>
                      <p className="text-muted text-sm">{formatDateTime(order.created_at)}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <Badge tone={status.tone}>{status.label}</Badge>
                      <span className="font-semibold">{formatMoney(order.total)}</span>
                    </div>
                  </Card>
                </li>
              )
            })}
          </ul>
          <Pagination
            page={page}
            hasPrevious={Boolean(orders.data.previous)}
            hasNext={Boolean(orders.data.next)}
            onChange={setPage}
          />
        </>
      )}
    </div>
  )
}
