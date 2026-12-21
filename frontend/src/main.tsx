import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createRouter, RouterProvider } from '@tanstack/react-router'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import './index.css'
import { ApiError } from './api/fetcher'
import { LocaleIntl } from './components/locale-intl'
import { showCookieLocale } from './lib/locale-store'
import { routeTree } from './routeTree.gen'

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
  // Back and forward return to where the user was on the page (DESIGN.md, usability).
  scrollRestoration: true,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}

const container = document.getElementById('root')
if (!container) throw new Error('Missing #root element in index.html')
const root = createRoot(container)

// The locale's files load before the first paint, so no screen flashes English first.
void showCookieLocale().finally(() =>
  root.render(
    <StrictMode>
      <LocaleIntl>
        <QueryClientProvider client={queryClient}>
          <RouterProvider router={router} />
        </QueryClientProvider>
      </LocaleIntl>
    </StrictMode>,
  ),
)
