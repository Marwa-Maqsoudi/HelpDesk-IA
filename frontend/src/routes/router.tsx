import { createBrowserRouter, type RouteObject } from 'react-router-dom'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { HomePage } from '@/pages/HomePage'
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
      { index: true, Component: HomePage },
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
