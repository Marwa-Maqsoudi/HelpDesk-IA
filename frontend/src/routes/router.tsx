import { createBrowserRouter, type RouteObject } from 'react-router-dom'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { NavigationErrorPage, NotFoundPage } from '@/pages/RouteFeedbackPage'

export const routes = [
  {
    path: '/',
    lazy: async () => {
      const { RootLayout } = await import('@/layouts/RootLayout')
      return { Component: RootLayout }
    },
    ErrorBoundary: NavigationErrorPage,
    HydrateFallback: LoadingSpinner,
    children: [
      {
        index: true,
        lazy: async () => {
          const [{ LandingPage }, { LandingNavbar }, { LandingFooter }] = await Promise.all([
            import('@/features/landing/LandingPage'),
            import('@/features/landing/components/LandingNavbar'),
            import('@/features/landing/components/LandingFooter'),
          ])
          return { Component: LandingPage, handle: { Header: LandingNavbar, Footer: LandingFooter } }
        },
      },
      {
        path: 'design-system',
        lazy: async () => {
          const { DesignSystemPage } = await import('@/pages/DesignSystemPage')
          return { Component: DesignSystemPage }
        },
      },
      { path: '*', Component: NotFoundPage },
    ],
  },
] satisfies RouteObject[]

export function createAppRouter() {
  return createBrowserRouter(routes, { basename: import.meta.env.BASE_URL })
}
