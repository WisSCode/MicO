import { Minus, Plus, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { errorMessage } from '@/api/errors'
import type { Product } from '@/api/generated/model'
import { FoodArt } from '@/components/FoodArt'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'
import { useCartActions } from '@/features/cart/useCart'
import { formatMoney } from '@/lib/format'

interface DishDialogProps {
  dish: Product
  canOrder: boolean
  onClose: () => void
  onAdded: (name: string) => void
}

/** Detalle del plato: extras, notas y cantidad, con el total a la vista. */
export function DishDialog({ dish, canOrder, onClose, onAdded }: DishDialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const [selected, setSelected] = useState<number[]>([])
  const [quantity, setQuantity] = useState(1)
  const [notes, setNotes] = useState('')
  const { add } = useCartActions()

  useEffect(() => {
    const dialog = ref.current
    if (!dialog || dialog.open) return
    // jsdom no implementa showModal
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')
  }, [])

  const groups = dish.option_groups
  const chosen = groups
    .flatMap((group) => group.options)
    .filter((option) => selected.includes(option.id))
  const extras = chosen.reduce((total, option) => total + Number(option.price_delta ?? 0), 0)
  const missing = groups.find(
    (group) =>
      group.options.filter((option) => selected.includes(option.id)).length <
      (group.min_select ?? 0),
  )

  const toggle = (group: Product['option_groups'][number], optionId: number) => {
    const ids = group.options.map((option) => option.id)
    const inGroup = selected.filter((id) => ids.includes(id))
    const max = group.max_select ?? 1
    if (inGroup.includes(optionId)) setSelected(selected.filter((id) => id !== optionId))
    else if (max === 1) setSelected([...selected.filter((id) => !ids.includes(id)), optionId])
    else if (inGroup.length < max) setSelected([...selected, optionId])
  }

  const label = !canOrder
    ? 'Comercio cerrado'
    : missing
      ? `Elige ${missing.name}`
      : `Agregar · ${formatMoney((Number(dish.price) + extras) * quantity)}`

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby="plato-titulo"
      className="rounded-card bg-surface text-foreground animate-rise m-auto max-h-[90dvh] w-[min(32rem,calc(100%-2rem))] overflow-y-auto shadow-2xl backdrop:bg-black/60 motion-reduce:animate-none"
    >
      <div className="relative">
        <FoodArt name={dish.name} image={dish.image} className="h-40 text-7xl" />
        <button
          type="button"
          aria-label="Cerrar"
          onClick={onClose}
          className="bg-surface absolute top-3 right-3 rounded-full p-2 shadow"
        >
          <X aria-hidden className="size-5" />
        </button>
      </div>
      <div className="space-y-4 p-5">
        <div>
          <h2 id="plato-titulo" className="text-xl font-bold">
            {dish.name}
          </h2>
          <p className="text-muted text-sm">{dish.description}</p>
        </div>
        {groups.map((group) => (
          <fieldset key={group.id} className="space-y-2">
            <legend className="font-semibold">
              {group.name}{' '}
              <span className="text-muted text-sm font-normal">
                {group.min_select ? 'obligatorio' : 'opcional'}, máximo {group.max_select ?? 1}
              </span>
            </legend>
            {group.options.map((option) => (
              <label
                key={option.id}
                className="rounded-control border-border has-checked:border-primary has-checked:bg-primary-soft flex min-h-11 items-center gap-3 border px-3 transition"
              >
                <input
                  type="checkbox"
                  className="accent-primary size-4"
                  disabled={option.is_available === false}
                  checked={selected.includes(option.id)}
                  onChange={() => {
                    toggle(group, option.id)
                  }}
                />
                <span className="grow">{option.name}</span>
                <span className="text-muted text-sm">+{formatMoney(option.price_delta ?? 0)}</span>
              </label>
            ))}
          </fieldset>
        ))}
        <label className="block text-sm font-medium">
          Notas para la cocina
          <input
            value={notes}
            maxLength={200}
            placeholder="Sin cebolla, por ejemplo"
            className="rounded-control border-border mt-1 min-h-11 w-full border px-3"
            onChange={(event) => {
              setNotes(event.target.value)
            }}
          />
        </label>
        {add.isError && <Alert>{errorMessage(add.error)}</Alert>}
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            aria-label="Quitar uno"
            disabled={quantity === 1}
            onClick={() => {
              setQuantity(quantity - 1)
            }}
          >
            <Minus aria-hidden className="size-4" />
          </Button>
          <span aria-live="polite" className="w-6 text-center font-bold">
            {quantity}
          </span>
          <Button
            variant="outline"
            aria-label="Añadir uno"
            disabled={quantity >= 20}
            onClick={() => {
              setQuantity(quantity + 1)
            }}
          >
            <Plus aria-hidden className="size-4" />
          </Button>
          <Button
            full
            disabled={!canOrder || Boolean(missing) || add.isPending}
            onClick={() => {
              add.mutate(
                { product_id: dish.id, quantity, option_ids: selected, notes },
                {
                  onSuccess: () => {
                    onAdded(dish.name)
                    onClose()
                  },
                },
              )
            }}
          >
            {label}
          </Button>
        </div>
      </div>
    </dialog>
  )
}
