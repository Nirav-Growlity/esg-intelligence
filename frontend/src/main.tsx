import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createRouter, RouterProvider } from '@tanstack/react-router'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { IntlProvider } from 'use-intl'

import './index.css'
import { ApiError } from './api/fetcher'
import { messagesFor } from './lib/messages'
import { routeTree } from './routeTree.gen'

const LOCALE = 'en'
const PUBLIC_PATHS = ['/login', '/reset-password', '/invitation']

// A 401 from any API call means the session ended (expired, user or org gone): back to sign-in.
function onApiError(error: unknown) {
  if (!(error instanceof ApiError) || error.status !== 401) return
  const path = router.state.location.pathname
  if (PUBLIC_PATHS.some((prefix) => path.startsWith(prefix))) return
  queryClient.clear()
  void router.navigate({ to: '/login' })
}

const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError: onApiError }),
  mutationCache: new MutationCache({ onError: onApiError }),
  defaultOptions: {
    queries: { retry: (count, error) => !(error instanceof ApiError) && count < 2 },
  },
})

const router = createRouter({
  routeTree,
  context: { queryClient },
  defaultPreload: 'intent',
  defaultPreloadStaleTime: 0,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}

const container = document.getElementById('root')
if (!container) throw new Error('Missing #root element in index.html')

createRoot(container).render(
  <StrictMode>
    <IntlProvider
      locale={LOCALE}
      messages={messagesFor(LOCALE)}
      timeZone={Intl.DateTimeFormat().resolvedOptions().timeZone}
    >
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </IntlProvider>
  </StrictMode>,
)
