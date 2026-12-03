import { QueryClient } from '@tanstack/react-query'
import { useSessionStore } from '@/session/store'
import { ApiError } from './errors'

export function createQueryClient(): QueryClient {
  const client = new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Un error 4xx no se arregla reintentando
        retry: (failures, error) =>
          !(error instanceof ApiError && error.status < 500) && failures < 2,
      },
    },
  })
  // Los datos de un usuario nunca quedan en caché para el siguiente
  useSessionStore.subscribe((state, previous) => {
    if (state.user?.id !== previous.user?.id) client.clear()
  })
  return client
}
