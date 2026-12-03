import { useMutation } from '@tanstack/react-query'
import { useState, type SyntheticEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { errorMessage } from '@/api/errors'
import { authVerifyEmailCreate } from '@/api/generated/auth/auth'
import type { VerifyEmailRequest } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'
import { TextField } from '@/components/ui/field'
import { useSessionStore } from '@/session/store'
import { AuthLayout } from './AuthLayout'

/** Destino del enlace del correo: confirma la cuenta con la contraseña del registro. */
export function VerifyEmailPage() {
  const [params] = useSearchParams()
  const uid = params.get('uid')
  const token = params.get('token')
  const navigate = useNavigate()
  const signIn = useSessionStore((state) => state.signIn)
  const [password, setPassword] = useState('')
  const verify = useMutation({
    mutationFn: (values: VerifyEmailRequest) => authVerifyEmailCreate(values),
    onSuccess: ({ access, user }) => {
      signIn(access, user)
      void navigate('/', { replace: true })
    },
  })

  if (!uid || !token) {
    return (
      <AuthLayout title="Enlace incompleto">
        <p>Abre el enlace completo que te enviamos por correo.</p>
        <Button asChild full>
          <Link to="/login">Ir a iniciar sesión</Link>
        </Button>
      </AuthLayout>
    )
  }

  const submit = (event: SyntheticEvent) => {
    event.preventDefault()
    verify.mutate({ uid, token, password })
  }

  return (
    <AuthLayout title="Confirma tu cuenta">
      <form className="space-y-4" onSubmit={submit}>
        {verify.isError && <Alert>{errorMessage(verify.error)}</Alert>}
        <TextField
          label="Contraseña"
          type="password"
          autoComplete="current-password"
          hint="La que elegiste al registrarte."
          required
          value={password}
          onChange={(event) => {
            setPassword(event.target.value)
          }}
        />
        <Button type="submit" full disabled={verify.isPending || !password}>
          {verify.isPending ? 'Confirmando…' : 'Confirmar cuenta'}
        </Button>
      </form>
    </AuthLayout>
  )
}
