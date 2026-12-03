import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router'
import { errorMessage } from '@/api/errors'
import { Button } from '@/components/ui/button'
import { Alert } from '@/components/ui/feedback'
import { AuthLayout } from '@/features/auth/AuthLayout'
import { logout } from '@/session/actions'

export function AdminInfoPage() {
  const signOut = useMutation({ mutationFn: logout })
  return (
    <AuthLayout title="Cuenta de administración">
      <p>
        La administración se hace desde el panel <code>/admin/</code> del servidor.
      </p>
      {signOut.isError && <Alert>{errorMessage(signOut.error)}</Alert>}
      <Button
        full
        disabled={signOut.isPending}
        onClick={() => {
          signOut.mutate()
        }}
      >
        Cerrar sesión
      </Button>
    </AuthLayout>
  )
}

export function NotFoundPage() {
  return (
    <AuthLayout title="Página no encontrada">
      <p>La dirección que abriste no existe.</p>
      <Button asChild full>
        <Link to="/">Volver al inicio</Link>
      </Button>
    </AuthLayout>
  )
}

export function CrashPage() {
  return (
    <AuthLayout title="Algo salió mal">
      <p>Tuvimos un problema al mostrar esta página.</p>
      <Button
        full
        onClick={() => {
          window.location.assign('/')
        }}
      >
        Volver a cargar
      </Button>
    </AuthLayout>
  )
}
