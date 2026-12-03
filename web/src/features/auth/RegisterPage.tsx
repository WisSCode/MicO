import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { ApiError, errorMessage } from '@/api/errors'
import { authRegisterCreate } from '@/api/generated/auth/auth'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'
import { SelectField, TextField } from '@/components/ui/field'
import { AuthLayout } from './AuthLayout'

// El servidor vuelve a validar todo; esto solo adelanta los errores más comunes
const schema = z.object({
  full_name: z.string().trim().min(1, 'Escribe tu nombre.').max(150, 'Máximo 150 caracteres.'),
  email: z.email('Escribe un correo válido.'),
  phone: z.string().max(20, 'Máximo 20 caracteres.'),
  password: z.string().min(8, 'Usa al menos 8 caracteres.').max(128, 'Máximo 128 caracteres.'),
  role: z.enum(['customer', 'merchant', 'courier']),
  vehicle_type: z.enum(['motorcycle', 'bicycle', 'car', 'on_foot']),
})

type Values = z.infer<typeof schema>
const DEFAULTS: Values = {
  full_name: '',
  email: '',
  phone: '',
  password: '',
  role: 'customer',
  vehicle_type: 'motorcycle',
}
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

export function RegisterPage() {
  const {
    register,
    handleSubmit,
    control,
    setError,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(schema),
    defaultValues: DEFAULTS,
  })
  const role = useWatch({ control, name: 'role' })
  const signUp = useMutation({
    mutationFn: ({ vehicle_type, ...values }: Values) =>
      authRegisterCreate(values.role === 'courier' ? { ...values, vehicle_type } : values),
    onError: (error) => {
      if (!(error instanceof ApiError)) return
      for (const field of FIELDS) {
        const message = error.fields[field]?.join(' ')
        if (message) setError(field, { message })
      }
    },
  })

  if (signUp.isSuccess) {
    return (
      <AuthLayout title="Revisa tu correo">
        <p>{signUp.data.detail}</p>
        <Button asChild full>
          <Link to="/login">Ir a iniciar sesión</Link>
        </Button>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Crea tu cuenta">
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) =>
          void handleSubmit((values) => {
            signUp.mutate(values)
          })(event)
        }
      >
        {signUp.isError && <Alert>{errorMessage(signUp.error)}</Alert>}
        <SelectField label="Quiero usar MicO como" {...register('role')}>
          <option value="customer">Cliente</option>
          <option value="merchant">Comercio</option>
          <option value="courier">Repartidor</option>
        </SelectField>
        {role === 'courier' && (
          <SelectField label="Vehículo" {...register('vehicle_type')}>
            <option value="motorcycle">Motocicleta</option>
            <option value="bicycle">Bicicleta</option>
            <option value="car">Automóvil</option>
            <option value="on_foot">A pie</option>
          </SelectField>
        )}
        <TextField
          label="Nombre completo"
          autoComplete="name"
          error={errors.full_name?.message}
          {...register('full_name')}
        />
        <TextField
          label="Correo"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register('email')}
        />
        <TextField
          label="Teléfono (opcional)"
          type="tel"
          autoComplete="tel"
          error={errors.phone?.message}
          {...register('phone')}
        />
        <TextField
          label="Contraseña"
          type="password"
          autoComplete="new-password"
          hint="Mínimo 8 caracteres, no solo números ni una contraseña común."
          error={errors.password?.message}
          {...register('password')}
        />
        <Button type="submit" full disabled={signUp.isPending}>
          {signUp.isPending ? 'Creando cuenta…' : 'Crear cuenta'}
        </Button>
      </form>
      <p className="text-muted text-center text-sm">
        ¿Ya tienes cuenta?{' '}
        <Link to="/login" className="text-primary font-semibold underline">
          Inicia sesión
        </Link>
      </p>
    </AuthLayout>
  )
}
