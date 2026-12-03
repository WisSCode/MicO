import { ArrowLeft, Bike, Clock, MapPin, Plus, ShoppingBag } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { useMerchantsProductsList, useMerchantsRetrieve } from '@/api/generated/merchants/merchants'
import type { PublicMerchant } from '@/api/generated/model'
import { FoodArt } from '@/components/FoodArt'
import { HeroBackground } from '@/components/Hero'
import { Badge, EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { useCartCount } from '@/features/cart/useCart'
import { todayHours } from '@/lib/delivery'
import { formatMoney } from '@/lib/format'
import { DishDialog } from './DishDialog'

export function StorePage() {
  const { slug = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const [added, setAdded] = useState('')
  const merchant = useMerchantsRetrieve(slug)
  const products = useMerchantsProductsList(slug, { page_size: 100 })
  const count = useCartCount(true)

  if (merchant.isError) {
    return <ErrorState error={merchant.error} onRetry={() => void merchant.refetch()} />
  }
  if (products.isError) {
    return <ErrorState error={products.error} onRetry={() => void products.refetch()} />
  }
  if (merchant.isPending || products.isPending) return <Spinner />

  const store = merchant.data
  const menu = products.data.results
  const categories = (store.categories as PublicMerchant['categories'] | undefined) ?? []
  const sections = [
    ...categories.map((category) => ({
      id: category.id,
      name: category.name,
      dishes: menu.filter((dish) => dish.category === category.id),
    })),
    {
      id: 0,
      name: categories.length ? 'Otros' : 'Menú',
      dishes: menu.filter((dish) => !categories.some((category) => category.id === dish.category)),
    },
  ].filter((section) => section.dishes.length > 0)
  const open = menu.find((dish) => String(dish.id) === params.get('plato'))

  return (
    <div className="space-y-6">
      <Link to="/cliente" className="text-primary inline-flex items-center gap-1 font-semibold">
        <ArrowLeft aria-hidden className="size-4" />
        Todos los comercios
      </Link>
      <header className="rounded-card animate-rise relative isolate flex flex-col items-start gap-3 overflow-hidden px-6 py-10 text-white motion-reduce:animate-none sm:px-10">
        <HeroBackground />
        <Badge tone={store.accepting_orders ? 'success' : 'warning'}>
          {store.accepting_orders ? 'Abierto' : 'Cerrado: puedes mirar el menú'}
        </Badge>
        <h1 className="text-4xl font-extrabold">{store.name}</h1>
        <p className="max-w-xl text-white/90">{store.description}</p>
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <li className="flex items-center gap-1.5">
            <Bike aria-hidden className="size-4" />
            Envío {formatMoney(store.delivery_fee ?? 0)}
          </li>
          <li className="flex items-center gap-1.5">
            <Clock aria-hidden className="size-4" />
            Hoy {todayHours(store)}
          </li>
          <li className="flex items-center gap-1.5">
            <MapPin aria-hidden className="size-4" />
            {store.address_line}
          </li>
        </ul>
      </header>

      {sections.length > 1 && (
        <nav
          aria-label="Categorías del menú"
          className="bg-background/90 sticky top-0 z-10 -mx-4 flex gap-2 overflow-x-auto px-4 py-3 backdrop-blur"
        >
          {sections.map((section) => (
            <button
              key={section.id}
              type="button"
              className="border-border bg-surface hover:bg-primary-soft rounded-full border px-4 py-2 text-sm font-semibold whitespace-nowrap transition"
              onClick={() => {
                document
                  .getElementById(`categoria-${String(section.id)}`)
                  ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
              }}
            >
              {section.name}
            </button>
          ))}
        </nav>
      )}

      {sections.length === 0 && <EmptyState title="Este comercio aún no tiene platos" />}
      {sections.map((section) => (
        <section key={section.id} id={`categoria-${String(section.id)}`} className="scroll-mt-20">
          <h2 className="mb-3 text-2xl font-bold">{section.name}</h2>
          <ul className="grid gap-4 md:grid-cols-2">
            {section.dishes.map((dish, index) => (
              <li
                key={dish.id}
                className="animate-rise motion-reduce:animate-none"
                style={{ animationDelay: `${String(index * 60)}ms` }}
              >
                <button
                  type="button"
                  disabled={dish.is_available === false}
                  onClick={() => {
                    setParams({ plato: String(dish.id) }, { replace: true })
                  }}
                  className="group rounded-card border-border bg-surface shadow-card flex h-full w-full overflow-hidden border text-left transition hover:shadow-xl disabled:opacity-60 motion-safe:hover:-translate-y-0.5"
                >
                  <span className="flex grow flex-col gap-1 p-4">
                    <span className="font-bold">{dish.name}</span>
                    <span className="text-muted line-clamp-2 text-sm">{dish.description}</span>
                    <span className="mt-auto flex items-center gap-2 pt-2">
                      <span className="text-primary font-bold">{formatMoney(dish.price)}</span>
                      {dish.option_groups.length > 0 && <Badge>Personalizable</Badge>}
                      {dish.is_available === false && <Badge tone="danger">Agotado</Badge>}
                    </span>
                  </span>
                  <span className="relative block w-32 shrink-0">
                    <FoodArt name={dish.name} image={dish.image} className="size-full min-h-32" />
                    <span className="bg-primary text-on-primary absolute right-2 bottom-2 rounded-full p-1.5 shadow-lg transition-transform motion-safe:group-hover:scale-125">
                      <Plus aria-hidden className="size-4" />
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}

      <p role="status" className="sr-only">
        {added && `${added} se agregó al carrito`}
      </p>
      {count > 0 && (
        <Link
          to="/cliente/carrito"
          className="bg-primary text-on-primary animate-rise fixed inset-x-4 bottom-20 z-10 mx-auto flex min-h-14 max-w-md items-center justify-center gap-3 rounded-full font-bold shadow-2xl motion-reduce:animate-none sm:bottom-6"
        >
          <ShoppingBag key={count} aria-hidden className="animate-pop size-5" />
          Ver carrito ({count})
        </Link>
      )}

      {open && (
        <DishDialog
          key={open.id}
          dish={open}
          canOrder={store.accepting_orders}
          onClose={() => {
            setParams({}, { replace: true })
          }}
          onAdded={setAdded}
        />
      )}
    </div>
  )
}
