import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  cartItemsCreate,
  cartItemsDestroy,
  cartItemsPartialUpdate,
  getCartRetrieveQueryKey,
  useCartRetrieve,
} from '@/api/generated/cart/cart'
import type { AddItemRequest } from '@/api/generated/model'

export function useCartCount(enabled: boolean): number {
  const cart = useCartRetrieve({ query: { enabled } })
  const items = (cart.data?.items as readonly { quantity?: number }[] | undefined) ?? []
  return items.reduce((total, item) => total + (item.quantity ?? 1), 0)
}

export function useCartActions() {
  const client = useQueryClient()
  // El servidor calcula precios y totales: tras cada cambio se vuelve a pedir
  const refresh = () => client.invalidateQueries({ queryKey: getCartRetrieveQueryKey() })
  return {
    add: useMutation({
      mutationFn: (item: AddItemRequest) => cartItemsCreate(item),
      onSuccess: refresh,
    }),
    setQuantity: useMutation({
      mutationFn: ({ id, quantity }: { id: number; quantity: number }) =>
        cartItemsPartialUpdate(id, { quantity }),
      onSettled: refresh,
    }),
    remove: useMutation({
      mutationFn: (id: number) => cartItemsDestroy(id),
      onSettled: refresh,
    }),
  }
}
