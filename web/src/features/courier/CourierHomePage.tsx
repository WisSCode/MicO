import { useCourierProfileRetrieve } from '@/api/generated/courier/courier'
import type { AvailabilityEnum } from '@/api/generated/model'
import { Hero } from '@/components/Hero'
import { Badge, Card, ErrorState, Spinner } from '@/components/ui/feedback'
import { APPROVAL_STATUS } from '@/features/orders/status'

const AVAILABILITY: Record<AvailabilityEnum, string> = {
  offline: 'Desconectado',
  available: 'Disponible',
  busy: 'En una entrega',
}

export function CourierHomePage() {
  const profile = useCourierProfileRetrieve()

  if (profile.isPending) return <Spinner />
  if (profile.isError) {
    return <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />
  }
  const approval = APPROVAL_STATUS[profile.data.approval_status]

  return (
    <div className="space-y-4">
      <Hero
        title="Tu estado"
        subtitle="Cada entrega lleva comida caliente a alguien que la espera."
      />
      <Card className="space-y-3">
        <div className="flex flex-wrap gap-2">
          <Badge tone={approval.tone}>{approval.label}</Badge>
          <Badge>{AVAILABILITY[profile.data.availability]}</Badge>
        </div>
        {profile.data.approval_status === 'pending' && (
          <p className="text-muted text-sm">
            Un administrador debe aprobar tu cuenta antes de que puedas tomar pedidos.
          </p>
        )}
      </Card>
    </div>
  )
}
