import { keepPreviousData } from '@tanstack/react-query'
import { Bike, ChevronRight, MapPin, Search, ShoppingBag, UtensilsCrossed } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAddressesList } from '@/api/generated/addresses/addresses'
import { useMerchantsList } from '@/api/generated/merchants/merchants'
import { useOrdersList } from '@/api/generated/orders/orders'
import { useProductsList } from '@/api/generated/products/products'
import { FoodArt } from '@/components/FoodArt'
import { HeroBackground } from '@/components/Hero'
import { Pagination } from '@/components/Pagination'
import { Button } from '@/components/ui/button'
import { EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { ORDER_STATUS } from '@/features/orders/status'
import { cn } from '@/lib/cn'
import { foodLook } from '@/lib/food'
import { formatMoney } from '@/lib/format'
import { MerchantCard } from './MerchantCard'

const SORTS = {
  nombre: 'Nombre',
  envio: 'Envío más barato',
  precio: 'Platos más económicos',
} as const

const STEPS = [
  { icon: UtensilsCrossed, title: 'Elige', text: 'Compara envío, precios y horarios.' },
  { icon: ShoppingBag, title: 'Pide', text: 'Un solo carrito, aunque pidas a varios comercios.' },
  { icon: Bike, title: 'Sigue', text: 'Mira en qué paso va tu pedido hasta que llegue.' },
]

const chip =
  'rounded-full border px-4 py-2 text-sm font-semibold whitespace-nowrap transition motion-safe:active:scale-95'
const chipState = (active: boolean) =>
  active
    ? 'border-primary bg-primary text-on-primary'
    : 'border-border bg-surface hover:bg-primary-soft'

export function MerchantsPage() {
  // Búsqueda y página viven en la URL: se pueden compartir y sobreviven a recargar
  const [params, setParams] = useSearchParams()
  const search = params.get('buscar') ?? ''
  const page = Math.max(1, Number(params.get('pagina')) || 1)
  const [category, setCategory] = useState('')
  const [onlyOpen, setOnlyOpen] = useState(false)
  const [sort, setSort] = useState<keyof typeof SORTS>('nombre')

  const merchants = useMerchantsList(
    { page, ...(search && { search }) },
    { query: { placeholderData: keepPreviousData } },
  )
  const dishes = useProductsList({ page_size: 100 })
  const addresses = useAddressesList()
  const active = useOrdersList({ active: true })

  const address =
    addresses.data?.results.find((item) => item.is_default) ?? addresses.data?.results[0]
  const all = merchants.data?.results ?? []
  const menu = dishes.data?.results ?? []
  const prices = new Map<number, number>()
  for (const dish of menu) {
    prices.set(dish.merchant, Math.min(prices.get(dish.merchant) ?? Infinity, Number(dish.price)))
  }
  const categoriesOf = (merchant: (typeof all)[number]) =>
    ((merchant.categories as (typeof merchant)['categories'] | undefined) ?? []).map(
      (item) => item.name,
    )
  const categories = [...new Set(all.flatMap(categoriesOf))]
  const fee = (merchant: (typeof all)[number]) => Number(merchant.delivery_fee ?? 0)
  const cheapest = all.length > 1 ? Math.min(...all.map(fee)) : null
  const shown = all
    .filter((merchant) => !onlyOpen || merchant.accepting_orders)
    .filter((merchant) => !category || categoriesOf(merchant).includes(category))
    .sort((a, b) =>
      sort === 'envio'
        ? fee(a) - fee(b)
        : sort === 'precio'
          ? (prices.get(a.id) ?? Infinity) - (prices.get(b.id) ?? Infinity)
          : a.name.localeCompare(b.name),
    )
  const current = active.data?.results[0]

  return (
    <div className="space-y-10">
      <section className="rounded-card relative isolate overflow-hidden px-6 py-10 text-white sm:px-12 sm:py-16">
        <HeroBackground />
        <div className="animate-rise max-w-xl space-y-5 motion-reduce:animate-none">
          <p className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1.5 text-sm backdrop-blur">
            <MapPin aria-hidden className="size-4" />
            {address ? `Entregar en ${address.label}: ${address.line}` : 'Entregas en Panamá'}
          </p>
          <h1 className="text-4xl font-extrabold text-balance sm:text-5xl">
            ¿Qué se te antoja hoy?
          </h1>
          <p className="text-lg text-white/90">
            Desayunos, almuerzos, cenas o un antojo: pide y sigue cada paso.
          </p>
          <form
            role="search"
            className="bg-surface rounded-control text-foreground flex max-w-lg gap-2 p-1.5 shadow-2xl"
            action={(data) => {
              const value = data.get('buscar')
              const term = typeof value === 'string' ? value.trim() : ''
              setParams(term ? { buscar: term } : {})
            }}
          >
            <input
              key={search}
              type="search"
              name="buscar"
              aria-label="Buscar comercios"
              placeholder="Buscar comercios…"
              defaultValue={search}
              className="rounded-control min-w-0 grow px-3"
            />
            <Button type="submit">
              <Search aria-hidden className="size-4" />
              Buscar
            </Button>
          </form>
        </div>
        <span
          aria-hidden
          className="animate-float absolute right-10 bottom-8 hidden text-7xl motion-reduce:animate-none lg:block"
        >
          🛵
        </span>
      </section>

      {current && (
        <Link
          to={`/cliente/pedidos/${String(current.id)}`}
          className="rounded-card bg-primary text-on-primary animate-rise flex items-center gap-4 p-4 shadow-lg motion-reduce:animate-none"
        >
          <Bike aria-hidden className="animate-float size-8 motion-reduce:animate-none" />
          <span className="grow">
            <strong className="block">Tu pedido de {current.merchant_name}</strong>
            {ORDER_STATUS[current.status ?? 'pending'].label}
          </span>
          <ChevronRight aria-hidden />
        </Link>
      )}

      {menu.length > 0 && (
        <section aria-labelledby="antojos" className="space-y-4">
          <h2 id="antojos" className="text-2xl font-bold">
            Antojos para hoy
          </h2>
          <ul className="-mx-4 flex snap-x scroll-px-4 gap-4 overflow-x-auto px-4 pt-1 pb-3">
            {menu.slice(0, 12).map((dish) => {
              const store = all.find((merchant) => merchant.id === dish.merchant)
              if (!store) return null
              return (
                <li key={dish.id} className="w-44 shrink-0 snap-start">
                  <Link
                    to={`/cliente/comercios/${store.slug ?? ''}?plato=${String(dish.id)}`}
                    className="group rounded-card border-border bg-surface shadow-card block h-full overflow-hidden border transition motion-safe:hover:-translate-y-1"
                  >
                    <FoodArt name={dish.name} image={dish.image} className="h-28" />
                    <span className="block space-y-1 p-3">
                      <span className="block truncate font-semibold">{dish.name}</span>
                      <span className="text-muted block truncate text-xs">{store.name}</span>
                      <span className="text-primary block font-bold">
                        {formatMoney(dish.price)}
                      </span>
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      <section aria-labelledby="comercios" className="space-y-4">
        <h2 id="comercios" className="text-2xl font-bold">
          Comida a domicilio en Panamá
        </h2>
        {categories.length > 0 && (
          <div role="group" aria-label="Categorías" className="flex gap-2 overflow-x-auto pb-1">
            {['', ...categories].map((name) => (
              <button
                key={name}
                type="button"
                aria-pressed={category === name}
                className={cn(chip, chipState(category === name))}
                onClick={() => {
                  setCategory(name)
                }}
              >
                {name ? `${foodLook(name).emoji} ${name}` : 'Todo'}
              </button>
            ))}
          </div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            aria-pressed={onlyOpen}
            className={cn(chip, chipState(onlyOpen))}
            onClick={() => {
              setOnlyOpen(!onlyOpen)
            }}
          >
            Abiertos ahora
          </button>
          <label className="flex items-center gap-2 text-sm font-medium">
            Ordenar por
            <select
              value={sort}
              className="rounded-control border-border bg-surface min-h-10 border px-3"
              onChange={(event) => {
                setSort(event.target.value as keyof typeof SORTS)
              }}
            >
              {Object.entries(SORTS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>

        {merchants.isPending ? (
          <Spinner />
        ) : merchants.isError ? (
          <ErrorState error={merchants.error} onRetry={() => void merchants.refetch()} />
        ) : shown.length === 0 ? (
          <EmptyState title="No encontramos comercios">
            Prueba con otra búsqueda o filtro.
          </EmptyState>
        ) : (
          <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {shown.map((merchant, index) => (
              <MerchantCard
                key={merchant.id}
                index={index}
                merchant={merchant}
                address={address}
                priceFrom={prices.get(merchant.id)}
                cheapestDelivery={fee(merchant) === cheapest}
              />
            ))}
          </ul>
        )}
        <Pagination
          page={page}
          hasPrevious={Boolean(merchants.data?.previous)}
          hasNext={Boolean(merchants.data?.next)}
          onChange={(next) => {
            setParams({ ...(search && { buscar: search }), pagina: String(next) })
          }}
        />
      </section>

      <section aria-labelledby="como" className="space-y-4">
        <h2 id="como" className="text-2xl font-bold">
          Así de fácil
        </h2>
        <ol className="grid gap-4 sm:grid-cols-3">
          {STEPS.map(({ icon: Icon, title, text }, index) => (
            <li key={title} className="rounded-card bg-primary-soft group p-6">
              <Icon
                aria-hidden
                className="text-primary mb-3 size-8 transition-transform motion-safe:group-hover:scale-125"
              />
              <h3 className="font-bold">
                {index + 1}. {title}
              </h3>
              <p className="text-muted text-sm">{text}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
