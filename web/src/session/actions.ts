import { authLogoutCreate, authMeRetrieve } from '@/api/generated/auth/auth'
import { refreshAccessToken } from '@/api/http'
import { useSessionStore } from './store'

let pendingRestore: Promise<void> | null = null

/** Recupera la sesión al abrir la app usando la cookie de refresh. */
export function restoreSession(): Promise<void> {
  pendingRestore ??= (async () => {
    const { epoch } = useSessionStore.getState()
    const token = await refreshAccessToken()
    const user = token ? await authMeRetrieve() : null
    // Si mientras tanto se inició o cerró sesión, manda lo más reciente
    if (useSessionStore.getState().epoch !== epoch) return
    if (token && user) {
      useSessionStore.getState().signIn(useSessionStore.getState().accessToken ?? token, user)
    } else {
      useSessionStore.getState().signOut()
    }
  })().finally(() => {
    pendingRestore = null
  })
  return pendingRestore
}

/** Cierra la sesión en el servidor; si falla, la sesión local se mantiene. */
export async function logout(): Promise<void> {
  await authLogoutCreate()
  useSessionStore.getState().signOut()
}
