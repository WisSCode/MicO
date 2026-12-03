import { useEffect, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import type { MeRoleEnum } from '@/api/generated/model'
import { ErrorState, Spinner } from '@/components/ui/feedback'
import { restoreSession } from '@/session/actions'
import { useSessionStore } from '@/session/store'
import { destinationFor, HOME_BY_ROLE } from './paths'

/** Espera a saber si hay sesión antes de decidir qué mostrar. */
export function SessionGate() {
  const status = useSessionStore((state) => state.status)
  const [failure, setFailure] = useState<unknown>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (useSessionStore.getState().status !== 'loading') return
    restoreSession().catch((error: unknown) => {
      setFailure(error)
    })
  }, [attempt])

  if (status !== 'loading') return <Outlet />
  return (
    <main className="mx-auto max-w-md px-4 py-16">
      {failure ? (
        <ErrorState
          error={failure}
          onRetry={() => {
            setFailure(null)
            setAttempt((value) => value + 1)
          }}
        />
      ) : (
        <Spinner />
      )}
    </main>
  )
}

export function HomeRedirect() {
  const user = useSessionStore((state) => state.user)
  return <Navigate to={user ? HOME_BY_ROLE[user.role] : '/login'} replace />
}

/** Login y registro: con sesión se vuelve a donde se iba o al inicio del rol. */
export function GuestOnly() {
  const user = useSessionStore((state) => state.user)
  const location = useLocation()
  if (!user) return <Outlet />
  const from = (location.state as { from?: unknown } | null)?.from
  return <Navigate to={destinationFor(user.role, from)} replace />
}

export function RequireRole({ allow }: { allow: MeRoleEnum }) {
  const user = useSessionStore((state) => state.user)
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (user.role !== allow) return <Navigate to={HOME_BY_ROLE[user.role]} replace />
  return <Outlet />
}
