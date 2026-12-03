import type { Address, Coordinates, PublicMerchant } from '@/api/generated/model'

/** Distancia en línea recta (km); orientativa, la cobertura la decide el servidor. */
export function distanceKm(a: Coordinates, b: Coordinates): number {
  const rad = (deg: number) => (deg * Math.PI) / 180
  const h =
    Math.sin(rad(b.latitude - a.latitude) / 2) ** 2 +
    Math.cos(rad(a.latitude)) *
      Math.cos(rad(b.latitude)) *
      Math.sin(rad(b.longitude - a.longitude) / 2) ** 2
  return 12742 * Math.asin(Math.sqrt(h))
}

export function coversAddress(merchant: PublicMerchant, address: Address): boolean {
  const radius = merchant.delivery_radius_m
  return !radius || distanceKm(merchant.location, address.location) * 1000 <= radius
}

/** Horario de hoy; en la API el lunes es 0. */
export function todayHours(merchant: PublicMerchant, now = new Date()): string {
  const weekday = (now.getDay() + 6) % 7
  const shifts = (merchant.hours as PublicMerchant['hours'] | undefined) ?? []
  const today = shifts
    .filter((shift) => shift.weekday === weekday)
    .map((shift) => `${shift.opens_at.slice(0, 5)}–${shift.closes_at.slice(0, 5)}`)
  return today.length ? today.join(' y ') : 'Hoy no abre'
}
