import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LocateFixed } from 'lucide-react'
import { useState, type SyntheticEvent } from 'react'
import { errorMessage } from '@/api/errors'
import { addressesCreate, getAddressesListQueryKey } from '@/api/generated/addresses/addresses'
import type { Coordinates } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'
import { TextField } from '@/components/ui/field'

/** Primera dirección del cliente, con la ubicación que da el navegador. */
export function AddressForm() {
  const client = useQueryClient()
  const [line, setLine] = useState('')
  const [reference, setReference] = useState('')
  const [location, setLocation] = useState<Coordinates | null>(null)
  const [denied, setDenied] = useState(false)
  const save = useMutation({
    mutationFn: (point: Coordinates) =>
      addressesCreate({ label: 'Casa', line, reference, location: point, is_default: true }),
    onSuccess: () => client.invalidateQueries({ queryKey: getAddressesListQueryKey() }),
  })

  const locate = () => {
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setDenied(false)
        setLocation({
          latitude: Number(coords.latitude.toFixed(6)),
          longitude: Number(coords.longitude.toFixed(6)),
        })
      },
      () => {
        setDenied(true)
      },
    )
  }
  const submit = (event: SyntheticEvent) => {
    event.preventDefault()
    if (location) save.mutate(location)
  }

  return (
    <form className="space-y-3" onSubmit={submit}>
      <p className="font-semibold">¿A dónde lo llevamos?</p>
      <TextField
        label="Dirección"
        required
        value={line}
        onChange={(event) => {
          setLine(event.target.value)
        }}
      />
      <TextField
        label="Referencia (opcional)"
        value={reference}
        onChange={(event) => {
          setReference(event.target.value)
        }}
      />
      <Button variant="secondary" onClick={locate}>
        <LocateFixed aria-hidden className="size-4" />
        {location ? 'Ubicación lista' : 'Usar mi ubicación'}
      </Button>
      {denied && <Alert>No pudimos obtener tu ubicación. Revisa los permisos del navegador.</Alert>}
      {save.isError && <Alert>{errorMessage(save.error)}</Alert>}
      <Button type="submit" full disabled={!location || !line || save.isPending}>
        Guardar dirección
      </Button>
    </form>
  )
}
