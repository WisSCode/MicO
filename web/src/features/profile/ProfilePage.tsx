import { useMutation } from '@tanstack/react-query'
import { errorMessage } from '@/api/errors'
import { Button } from '@/components/ui/button'
import { Alert, Card } from '@/components/ui/feedback'
import { logout } from '@/session/actions'
import { useSessionStore } from '@/session/store'

export function ProfilePage() {
  const user = useSessionStore((state) => state.user)
  const signOut = useMutation({ mutationFn: logout })
  if (!user) return null

  return (
    <div className="max-w-md space-y-4">
      <h1 className="text-2xl font-bold">Mi perfil</h1>
      <Card>
        <dl className="space-y-3">
          {[
            ['Nombre', user.full_name],
            ['Correo', user.email],
            ['Teléfono', user.phone],
          ].map(([term, value]) => (
            <div key={term}>
              <dt className="text-muted text-sm">{term}</dt>
              <dd>{value?.length ? value : 'Sin registrar'}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {signOut.isError && <Alert>{errorMessage(signOut.error)}</Alert>}
      <Button
        variant="outline"
        disabled={signOut.isPending}
        onClick={() => {
          signOut.mutate()
        }}
      >
        Cerrar sesión
      </Button>
    </div>
  )
}
