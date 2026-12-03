import { Bike, Clock, MapPin } from 'lucide-react'
import { Link } from 'react-router'
import type { Address, PublicMerchant } from '@/api/generated/model'
import { FoodArt } from '@/components/FoodArt'
import { Badge } from '@/components/ui/feedback'
import { coversAddress, distanceKm, todayHours } from '@/lib/delivery'
import { formatMoney } from '@/lib/format'

interface MerchantCardProps {
  merchant: PublicMerchant
  address: Address | undefined
  priceFrom: number | undefined
  cheapestDelivery: boolean
  index: number
}

export function MerchantCard({
  merchant,
  address,
  priceFrom,
  cheapestDelivery,
  index,
}: MerchantCardProps) {
  const categories = (merchant.categories as PublicMerchant['categories'] | undefined) ?? []
  const look = [merchant.name, ...categories.map((category) => category.name)].join(' ')
  return (
    <li
      className="animate-rise motion-reduce:animate-none"
      style={{ animationDelay: `${String(index * 80)}ms` }}
    >
      <Link
        to={`/cliente/comercios/${merchant.slug ?? ''}`}
        className="group rounded-card border-border bg-surface shadow-card block h-full overflow-hidden border transition duration-300 hover:shadow-xl motion-safe:hover:-translate-y-1.5"
      >
        <div className="relative">
          <FoodArt name={look} image={merchant.logo} className="h-36" />
          <div className="absolute top-3 left-3 flex gap-2">
            <Badge tone={merchant.accepting_orders ? 'success' : 'warning'}>
              {merchant.accepting_orders ? 'Abierto' : 'Cerrado'}
            </Badge>
            {cheapestDelivery && <Badge tone="neutral">Envío más barato</Badge>}
          </div>
        </div>
        <div className="space-y-3 p-5">
          <div>
            <h3 className="text-lg font-bold">{merchant.name}</h3>
            <p className="text-muted line-clamp-1 text-sm">
              {categories.map((category) => category.name).join(' · ') || merchant.description}
            </p>
          </div>
          <ul className="text-muted space-y-1 text-sm">
            <li className="flex items-center gap-2">
              <Bike aria-hidden className="size-4" />
              Envío {formatMoney(merchant.delivery_fee ?? 0)}
              {priceFrom !== undefined && <span>· Platos desde {formatMoney(priceFrom)}</span>}
            </li>
            <li className="flex items-center gap-2">
              <Clock aria-hidden className="size-4" />
              Hoy {todayHours(merchant)}
            </li>
            <li className="flex items-center gap-2">
              <MapPin aria-hidden className="size-4" />
              {address
                ? `A ${distanceKm(merchant.location, address.location).toFixed(1)} km de ${address.label}`
                : merchant.address_line}
            </li>
          </ul>
          {address && !coversAddress(merchant, address) && (
            <Badge tone="danger">No llega a tu dirección</Badge>
          )}
        </div>
      </Link>
    </li>
  )
}
