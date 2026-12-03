import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Bike, LocateFixed, MapPin, Power } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '@/api/errors'
import {
  courierAvailabilityUpdate,
  courierLocationUpdate,
  courierOrdersClaimCreate,
  useCourierAvailableOrdersList,
  useCourierProfileRetrieve,
} from '@/api/generated/courier/courier'
import type { AvailabilityEnum, Order, SettableAvailabilityEnum } from '@/api/generated/model'
import { useOrdersList } from '@/api/generated/orders/orders'
import { Hero } from '@/components/Hero'
import { Button } from '@/components/ui/button'
import { Alert, Badge, Card, EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { OrderActions } from '@/features/orders/OrderActions'
import { APPROVAL_STATUS, ORDER_STATUS } from '@/features/orders/status'
import { formatMoney } from '@/lib/format'

const AVAILABILITY: Record<AvailabilityEnum, string> = {
  offline: 'Desconectado',
  available: 'Disponible',
  busy: 'En una entrega',
}

const mapLink = ({ latitude, longitude }: { latitude: number; longitude: number }) =>
  `https://www.openstreetmap.org/?mlat=${String(latitude)}&mlon=${String(longitude)}#map=17/${String(latitude)}/${String(longitude)}`

/** Envía la posición al servidor cada 30 s mientras el repartidor está activo. */
function useShareLocation(active: boolean) {
  const client = useQueryClient()
  // Sin geolocalización (contexto no seguro o navegador antiguo) no hay nada que intentar
  const supported = Boolean((navigator as Partial<Navigator>).geolocation)
  const [status, setStatus] = useState<'unknown' | 'shared' | 'failed'>(
    supported ? 'unknown' : 'failed',
  )

  const share = useCallback(() => {
    const geolocation = (navigator as Partial<Navigator>).geolocation
    if (!geolocation) return
    geolocation.getCurrentPosition(
      ({ coords }) => {
        courierLocationUpdate({
          latitude: Number(coords.latitude.toFixed(6)),
          longitude: Number(coords.longitude.toFixed(6)),
        })
          .then(() => {
            setStatus('shared')
            return client.invalidateQueries({ queryKey: ['/api/v1/courier/available-orders/'] })
          })
          .catch(() => {
            setStatus('failed')
          })
      },
      () => {
        setStatus('failed')
      },
    )
  }, [client])

  useEffect(() => {
    if (!active) return
    share()
    const timer = window.setInterval(share, 30_000)
    return () => {
      window.clearInterval(timer)
    }
  }, [active, share])

  return { status, share }
}

function Delivery({ order }: { order: Order }) {
  const status = order.status ?? 'pending'
  const toCustomer = status === 'on_the_way'
  return (
    <Card className="animate-rise border-primary space-y-3 border-2 motion-reduce:animate-none">
      <div className="flex flex-wrap justify-between gap-2">
        <h3 className="font-bold">
          #{order.id} · {order.merchant_name}
        </h3>
        <Badge tone={ORDER_STATUS[status].tone}>{ORDER_STATUS[status].label}</Badge>
      </div>
      <p className="text-sm">
        {toCustomer
          ? `Entrega a ${order.customer_name}: ${order.delivery_address}. ${order.delivery_reference ?? ''}`
          : `Recoge en ${order.merchant_name}`}
      </p>
      {toCustomer && order.customer_phone && (
        <a className="text-primary text-sm underline" href={`tel:${order.customer_phone}`}>
          Llamar al cliente
        </a>
      )}
      {order.payment_method === 'cash' && (
        <p className="bg-warning-soft rounded-control p-2 text-sm font-semibold">
          Cobra {formatMoney(order.total)} en efectivo
        </p>
      )}
      <Button asChild variant="outline">
        <a
          href={mapLink(toCustomer ? order.delivery_location : order.merchant_location)}
          target="_blank"
          rel="noreferrer"
        >
          <MapPin aria-hidden className="size-4" />
          Ver en el mapa
        </a>
      </Button>
      <OrderActions order={order} />
    </Card>
  )
}

function AvailableOrders() {
  const client = useQueryClient()
  const available = useCourierAvailableOrdersList(undefined, {
    query: { refetchInterval: 10_000 },
  })
  const claim = useMutation({
    mutationFn: (id: number) => courierOrdersClaimCreate(id),
    onSettled: () => client.invalidateQueries(),
  })

  return (
    <section className="space-y-3">
      <h2 className="text-xl font-bold">Pedidos cerca de ti</h2>
      {claim.isError && <Alert>{errorMessage(claim.error)}</Alert>}
      {available.isPending ? (
        <Spinner />
      ) : available.isError ? (
        <ErrorState error={available.error} onRetry={() => void available.refetch()} />
      ) : available.data.results.length === 0 ? (
        <EmptyState title="No hay pedidos por ahora">
          Te aparecerán aquí al estar listos.
        </EmptyState>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {available.data.results.map((order) => (
            <li key={order.id}>
              <Card className="animate-rise space-y-2 motion-reduce:animate-none">
                <h3 className="font-bold">{order.merchant_name}</h3>
                <p className="text-muted text-sm">
                  {order.pickup_address} · a {(order.distance_m / 1000).toFixed(1)} km
                </p>
                <p className="text-primary text-lg font-bold">
                  Ganas {formatMoney(order.delivery_fee)} de envío
                </p>
                <Button
                  full
                  disabled={claim.isPending}
                  onClick={() => {
                    claim.mutate(order.id)
                  }}
                >
                  Tomar pedido
                </Button>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export function CourierHomePage() {
  const client = useQueryClient()
  const profile = useCourierProfileRetrieve()
  const approved = profile.data?.approval_status === 'approved'
  const orders = useOrdersList(
    { active: true },
    { query: { enabled: approved, refetchInterval: 10_000 } },
  )
  const toggle = useMutation({
    mutationFn: (availability: SettableAvailabilityEnum) =>
      courierAvailabilityUpdate({ availability }),
    onSettled: () => client.invalidateQueries(),
  })
  const online = approved && profile.data?.availability !== 'offline'
  const location = useShareLocation(online)

  if (profile.isPending) return <Spinner />
  if (profile.isError) {
    return <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />
  }
  const { availability, approval_status } = profile.data
  const approval = APPROVAL_STATUS[approval_status]
  const current = orders.data?.results ?? []

  return (
    <div className="space-y-5">
      <Hero
        title="Tu estado"
        subtitle="Cada entrega lleva comida caliente a alguien que la espera."
      />
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Bike
            aria-hidden
            className={online ? 'text-primary animate-float size-8' : 'text-muted size-8'}
          />
          <Badge tone={approval.tone}>{approval.label}</Badge>
          <Badge tone={online ? 'success' : 'neutral'}>{AVAILABILITY[availability]}</Badge>
        </div>
        {approved && availability !== 'busy' && (
          <Button
            disabled={toggle.isPending}
            variant={online ? 'outline' : 'primary'}
            onClick={() => {
              toggle.mutate(online ? 'offline' : 'available')
            }}
          >
            <Power aria-hidden className="size-4" />
            {online ? 'Desconectarme' : 'Conectarme'}
          </Button>
        )}
      </Card>
      {toggle.isError && <Alert>{errorMessage(toggle.error)}</Alert>}
      {approval_status === 'pending' && (
        <Alert tone="warning">
          Un administrador debe aprobar tu cuenta antes de que puedas tomar pedidos.
        </Alert>
      )}
      {online && location.status === 'failed' && (
        <div className="space-y-2">
          <Alert>Sin tu ubicación no podemos mostrarte pedidos. Revisa los permisos.</Alert>
          <Button variant="outline" onClick={location.share}>
            <LocateFixed aria-hidden className="size-4" />
            Reintentar ubicación
          </Button>
        </div>
      )}
      {current.map((order) => (
        <Delivery key={order.id} order={order} />
      ))}
      {availability === 'available' && current.length === 0 && <AvailableOrders />}
    </div>
  )
}
