import type { ApprovalStatusEnum, OrderStatusEnum } from '@/api/generated/model'
import type { Tone } from '@/components/ui/feedback'

export const ORDER_STATUS: Record<OrderStatusEnum, { label: string; tone: Tone }> = {
  pending: { label: 'Pendiente', tone: 'warning' },
  accepted: { label: 'Aceptado', tone: 'neutral' },
  preparing: { label: 'En preparación', tone: 'neutral' },
  ready: { label: 'Listo para recoger', tone: 'neutral' },
  on_the_way: { label: 'En camino', tone: 'neutral' },
  delivered: { label: 'Entregado', tone: 'success' },
  cancelled: { label: 'Cancelado', tone: 'danger' },
}

export const APPROVAL_STATUS: Record<ApprovalStatusEnum, { label: string; tone: Tone }> = {
  pending: { label: 'En revisión', tone: 'warning' },
  approved: { label: 'Aprobado', tone: 'success' },
  suspended: { label: 'Suspendido', tone: 'danger' },
}
