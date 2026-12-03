import { vi } from 'vitest'
import type { Me, MeRoleEnum } from '@/api/generated/model'

type Handler = (request: { headers: Headers }) => Response

export const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

export const problem = (
  status: number,
  code: string,
  detail: string,
  errors?: Record<string, string[]>,
): Response => json({ status, code, detail, errors }, status)

export const makeUser = (role: MeRoleEnum): Me => ({
  id: 1,
  email: `${role}@mico.test`,
  full_name: 'Persona de prueba',
  phone: '',
  avatar: null,
  role,
  courier_profile: null,
  merchants: [],
})

/** Sustituye `fetch`; las claves son `MÉTODO ruta` relativas a /api/v1/. */
export function fakeApi(handlers: Record<string, Handler>): (key: string) => number {
  const seen: string[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string, init: RequestInit = {}) => {
      const path = new URL(input).pathname.replace('/api/v1/', '')
      const key = `${init.method ?? 'GET'} ${path}`
      seen.push(key)
      const handler = handlers[key]
      if (!handler) return Promise.reject(new Error(`Petición sin simular: ${key}`))
      return Promise.resolve(handler({ headers: new Headers(init.headers) }))
    }),
  )
  return (key) => seen.filter((item) => item === key).length
}
