import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import { RouterProvider } from 'react-router/dom'
import type { createBrowserRouter } from 'react-router'

interface AppProps {
  queryClient: QueryClient
  router: ReturnType<typeof createBrowserRouter>
}

export default function App({ queryClient, router }: AppProps) {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
