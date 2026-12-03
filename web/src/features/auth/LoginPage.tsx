import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { errorMessage } from '@/api/errors'
import { authLoginCreate } from '@/api/generated/auth/auth'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'
import { TextField } from '@/components/ui/field'
import { useSessionStore } from '@/session/store'
import { AuthLayout } from './AuthLayout'

const schema = z.object({
  email: z.email('Escribe un correo válido.'),
  password: z.string().min(1, 'Escribe tu contraseña.'),
})

export function LoginPage() {
  const signIn = useSessionStore((state) => state.signIn)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(schema), defaultValues: { email: '', password: '' } })
  // La redirección la hace la ruta (GuestOnly) al aparecer la sesión
  const login = useMutation({
    mutationFn: (values: z.infer<typeof schema>) => authLoginCreate(values),
    onSuccess: ({ access, user }) => {
      signIn(access, user)
    },
  })

  return (
    <AuthLayout title="Inicia sesión">
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) =>
          void handleSubmit((values) => {
            login.mutate(values)
          })(event)
        }
      >
        {login.isError && <Alert>{errorMessage(login.error)}</Alert>}
        <TextField
          label="Correo"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register('email')}
        />
        <TextField
          label="Contraseña"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register('password')}
        />
        <Button type="submit" full disabled={login.isPending}>
          {login.isPending ? 'Entrando…' : 'Entrar'}
        </Button>
      </form>
      <p className="text-muted text-center text-sm">
        ¿No tienes cuenta?{' '}
        <Link to="/registro" className="text-primary font-semibold underline">
          Regístrate
        </Link>
      </p>
    </AuthLayout>
  )
}
