import { useSessionStore } from '@/session/store'
import { toApiError } from './errors'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'
// Las rutas del cliente generado ya incluyen /api/v1
const API_ORIGIN = API_URL.replace(/\/api\/v1\/?$/, '')
const REFRESH_PATH = '/api/v1/auth/refresh/'

/** En estas rutas un 401 es la respuesta, no un access token vencido. */
const NO_RETRY = /\/auth\/(login|register|verify-email|refresh|logout)\/$/

function send(path: string, options: RequestInit = {}, token?: string | null): Promise<Response> {
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  // `include` envía la cookie HttpOnly de sesión
  return fetch(`${API_ORIGIN}${path}`, { ...options, headers, credentials: 'include' })
}

/** El `user_id` del JWT, sin validar la firma (eso lo hace el servidor). */
function tokenUserId(token: string): string | null {
  try {
    const payload = token.split('.')[1] ?? ''
    const decoded = JSON.parse(atob(payload.replace(/-/g, '+').replace(/_/g, '/'))) as {
      user_id?: string | number
    }
    return decoded.user_id === undefined ? null : String(decoded.user_id)
  } catch {
    return null
  }
}

async function requestNewToken(): Promise<string | null> {
  const { epoch } = useSessionStore.getState()
  const response = await send(REFRESH_PATH, { method: 'POST' })
  // La sesión cambió mientras esperábamos: esta respuesta ya no aplica
  if (useSessionStore.getState().epoch !== epoch) return useSessionStore.getState().accessToken
  if (response.status === 401 || response.status === 403) return null
  if (!response.ok) throw await toApiError(response)

  const { access } = (await response.json()) as { access: string }
  const { user } = useSessionStore.getState()
  // Otra pestaña inició sesión con otra cuenta: no seguir actuando como la anterior
  const tokenUser = tokenUserId(access)
  if (user && tokenUser !== null && tokenUser !== String(user.id)) return null
  useSessionStore.setState({ accessToken: access })
  return access
}

let pendingRefresh: Promise<string | null> | null = null

/**
 * Renueva el access token. El refresh token rota en cada uso, así que solo puede haber una
 * renovación a la vez: entre llamadas (promesa compartida) y entre pestañas (Web Locks).
 * Devuelve `null` si ya no hay sesión; lanza si el servidor no se pudo consultar.
 */
export function refreshAccessToken(): Promise<string | null> {
  pendingRefresh ??= (async () => {
    // Web Locks no existe en contextos no seguros ni en jsdom
    const locks = (navigator as Partial<Navigator>).locks
    return locks
      ? await locks.request<Promise<string | null>>('mico-refresh', requestNewToken)
      : requestNewToken()
  })().finally(() => {
    pendingRefresh = null
  })
  return pendingRefresh
}

/** Mutador del cliente generado por Orval: añade la sesión y convierte los errores. */
export async function http<T>(path: string, options?: RequestInit): Promise<T> {
  const { accessToken, epoch } = useSessionStore.getState()
  let response = await send(path, options, accessToken)

  if (response.status === 401 && accessToken && !NO_RETRY.test(path)) {
    const current = useSessionStore.getState().accessToken
    const token = current && current !== accessToken ? current : await refreshAccessToken()
    if (token) {
      response = await send(path, options, token)
    } else if (useSessionStore.getState().epoch === epoch) {
      useSessionStore.getState().signOut()
    }
  }

  if (!response.ok) throw await toApiError(response)
  if (response.status === 204 || response.status === 205) return undefined as T
  return (await response.json()) as T
}
