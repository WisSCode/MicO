import type { MeRoleEnum } from '@/api/generated/model'

export const HOME_BY_ROLE: Record<MeRoleEnum, string> = {
  customer: '/cliente',
  merchant: '/comercio',
  courier: '/repartidor',
  admin: '/admin-info',
}

/** A dónde ir tras iniciar sesión: solo se respeta una ruta propia del rol. */
export function destinationFor(role: MeRoleEnum, from: unknown): string {
  const home = HOME_BY_ROLE[role]
  if (typeof from !== 'string') return home
  return from === home || from.startsWith(`${home}/`) ? from : home
}
