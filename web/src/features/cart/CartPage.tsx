import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Banknote, CreditCard, Minus, Plus, Smartphone, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { errorMessage } from '@/api/errors'
import { useAddressesList } from '@/api/generated/addresses/addresses'
import { getCartRetrieveQueryKey, useCartRetrieve } from '@/api/generated/cart/cart'
import { checkoutCreate } from '@/api/generated/checkout/checkout'
import { useMerchantsList } from '@/api/generated/merchants/merchants'
import type { PaymentMethodEnum } from '@/api/generated/model'
import { getOrdersListQueryKey } from '@/api/generated/orders/orders'
import { FoodArt } from '@/components/FoodArt'
import { Button } from '@/components/ui/button'
import { Alert, Card, EmptyState, ErrorState, Spinner } from '@/components/ui/feedback'
import { SelectField } from '@/components/ui/field'
import { formatMoney } from '@/lib/format'
import { AddressForm } from './AddressForm'
import { useCartActions } from './useCart'

const METHODS = [
  { value: 'cash', label: 'Efectivo', icon: Banknote },
  { value: 'card', label: 'Tarjeta', icon: CreditCard },
  { value: 'yappy', label: 'Yappy', icon: Smartphone },
] as const

export function CartPage() {
  const cart = useCartRetrieve()
  const addresses = useAddressesList()
  const merchants = useMerchantsList({ page_size: 100 })
  const { setQuantity, remove } = useCartActions()
  const client = useQueryClient()
  const navigate = useNavigate()
  const [addressId, setAddressId] = useState<number | null>(null)
  const [method, setMethod] = useState<PaymentMethodEnum>('cash')

  const pay = useMutation({
    mutationFn: (address_id: number) => checkoutCreate({ address_id, payment_method: method }),
    onSuccess: async ({ orders }) => {
      const [first] = orders
      await navigate(
        first && orders.length === 1 ? `/cliente/pedidos/${String(first.id)}` : '/cliente/pedidos',
      )
      await Promise.all([
        client.invalidateQueries({ queryKey: getCartRetrieveQueryKey() }),
        client.invalidateQueries({ queryKey: getOrdersListQueryKey() }),
      ])
    },
  })

  if (cart.isError) return <ErrorState error={cart.error} onRetry={() => void cart.refetch()} />
  if (cart.isPending || addresses.isPending) return <Spinner />
  const { items, subtotal } = cart.data
  if (items.length === 0) {
    return (
      <div className="mx-auto max-w-md space-y-4">
        <EmptyState title="Tu carrito está vacío 🛒">Elige algo rico para empezar.</EmptyState>
        <Button asChild full>
          <Link to="/cliente">Ver comercios</Link>
        </Button>
      </div>
    )
  }

  const saved = addresses.data?.results ?? []
  const address =
    saved.find((item) => item.id === addressId) ?? saved.find((item) => item.is_default) ?? saved[0]
  const storeIds = [...new Set(items.map((item) => item.merchant_id))]
  const fees = storeIds.map(
    (id) => merchants.data?.results.find((merchant) => merchant.id === id)?.delivery_fee,
  )
  // Si no se conoce algún envío, no se muestra un total que podría ser falso
  const delivery = fees.every((fee) => fee !== undefined)
    ? fees.reduce((total, fee) => total + Number(fee), 0)
    : null
  const changeError = setQuantity.error ?? remove.error

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_22rem]">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">Tu carrito</h1>
        {changeError && <Alert>{errorMessage(changeError)}</Alert>}
        {storeIds.map((storeId) => (
          <Card key={storeId} className="space-y-2">
            <h2 className="font-bold">
              {items.find((item) => item.merchant_id === storeId)?.merchant_name}
            </h2>
            <ul className="divide-border divide-y">
              {items
                .filter((item) => item.merchant_id === storeId)
                .map((item) => {
                  const quantity = item.quantity ?? 1
                  return (
                    <li key={item.id} className="animate-rise flex gap-3 py-3">
                      <FoodArt
                        name={item.product_name}
                        className="rounded-control size-16 shrink-0 text-3xl"
                      />
                      <div className="grow">
                        <p className="font-semibold">{item.product_name}</p>
                        <p className="text-muted text-sm">
                          {[...item.options.map((option) => option.name), item.notes]
                            .filter(Boolean)
                            .join(' · ')}
                        </p>
                        {!item.is_available && <Alert>Ya no está disponible: quítalo.</Alert>}
                        <div className="mt-1 flex items-center gap-2">
                          <Button
                            variant="outline"
                            aria-label={
                              quantity === 1
                                ? `Quitar ${item.product_name}`
                                : `Una menos de ${item.product_name}`
                            }
                            onClick={() => {
                              if (quantity === 1) remove.mutate(item.id)
                              else setQuantity.mutate({ id: item.id, quantity: quantity - 1 })
                            }}
                          >
                            {quantity === 1 ? (
                              <Trash2 aria-hidden className="size-4" />
                            ) : (
                              <Minus aria-hidden className="size-4" />
                            )}
                          </Button>
                          <span className="w-6 text-center font-bold">{quantity}</span>
                          <Button
                            variant="outline"
                            aria-label={`Una más de ${item.product_name}`}
                            disabled={quantity >= 20}
                            onClick={() => {
                              setQuantity.mutate({ id: item.id, quantity: quantity + 1 })
                            }}
                          >
                            <Plus aria-hidden className="size-4" />
                          </Button>
                        </div>
                      </div>
                      <span className="font-bold">{formatMoney(item.line_total)}</span>
                    </li>
                  )
                })}
            </ul>
          </Card>
        ))}
      </div>

      <Card className="space-y-4 lg:sticky lg:top-4">
        {address ? (
          <>
            <SelectField
              label="Entregar en"
              value={address.id}
              onChange={(event) => {
                setAddressId(Number(event.target.value))
              }}
            >
              {saved.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label} · {item.line}
                </option>
              ))}
            </SelectField>
            <fieldset>
              <legend className="mb-2 text-sm font-medium">Forma de pago</legend>
              <div className="grid grid-cols-3 gap-2">
                {METHODS.map(({ value, label, icon: Icon }) => (
                  <label
                    key={value}
                    className="rounded-control border-border has-checked:border-primary has-checked:bg-primary-soft has-focus-visible:outline-primary flex cursor-pointer flex-col items-center gap-1 border p-3 text-sm font-semibold transition has-focus-visible:outline-2"
                  >
                    <input
                      type="radio"
                      name="pago"
                      className="sr-only"
                      checked={method === value}
                      onChange={() => {
                        setMethod(value)
                      }}
                    />
                    <Icon aria-hidden className="size-5" />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            <dl className="space-y-1 text-sm">
              <div className="flex justify-between">
                <dt>Subtotal</dt>
                <dd>{formatMoney(subtotal)}</dd>
              </div>
              {delivery !== null && (
                <>
                  <div className="flex justify-between">
                    <dt>Envío ({storeIds.length})</dt>
                    <dd>{formatMoney(delivery)}</dd>
                  </div>
                  <div className="border-border flex justify-between border-t pt-2 text-lg font-bold">
                    <dt>Total</dt>
                    <dd>{formatMoney(Number(subtotal) + delivery)}</dd>
                  </div>
                </>
              )}
            </dl>
            {pay.isError && <Alert>{errorMessage(pay.error)}</Alert>}
            <Button
              full
              disabled={pay.isPending || items.some((item) => !item.is_available)}
              onClick={() => {
                pay.mutate(address.id)
              }}
            >
              {pay.isPending ? 'Enviando…' : 'Confirmar pedido'}
            </Button>
          </>
        ) : (
          <AddressForm />
        )}
      </Card>
    </div>
  )
}
