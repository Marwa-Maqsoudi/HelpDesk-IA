import { createBrowserRouter, type RouteObject } from 'react-router-dom'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { NavigationErrorPage, NotFoundPage } from '@/pages/RouteFeedbackPage'
import { clearInvitation } from '@/features/auth/invitationContext'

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
  {
    lazy: async () => ({ Component: (await import('@/features/auth/AuthLayout')).AuthLayout }),
    ErrorBoundary: NavigationErrorPage,
    HydrateFallback: LoadingSpinner,
    children: [
      { path: '/login', lazy: async () => ({ Component: (await import('@/features/auth/LoginPage')).LoginPage }) },
      { path: '/join', lazy: async () => ({ Component: (await import('@/features/auth/JoinPage')).JoinPage }) },
      { path: '/join/success', lazy: async () => ({ Component: (await import('@/features/auth/JoinPage')).JoinSuccessPage }) },
      { path: '/accept-invitation', lazy: async () => ({ Component: (await import('@/features/auth/InvitationPage')).InvitationPage }) },
      { path: '/invitation/register', lazy: async () => ({ Component: (await import('@/features/auth/InvitationPage')).RegisterPage }) },
      { path: '/invitation/reactivate', lazy: async () => ({ Component: (await import('@/features/auth/InvitationPage')).ReactivatePage }) },
      { path: '/invitation/success', lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).InvitationSuccess }) },
      { path: '/403', lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).AccessDenied }) },
      { path: '/session-expired', lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).SessionExpired }) },
      {
        lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).RequireAuth }),
        children: [
          { path: '/select-organization', lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).SelectOrganization }) },
          { path: '/agent', lazy: async () => { const { Workspace } = await import('@/features/auth/WorkspacePages'); return { Component: () => <Workspace area="agent" /> } } },
          { path: '/organization', lazy: async () => { const { Workspace } = await import('@/features/auth/WorkspacePages'); return { Component: () => <Workspace area="organization" /> } } },
          { path: '/admin', lazy: async () => { const { Workspace } = await import('@/features/auth/WorkspacePages'); return { Component: () => <Workspace area="admin" /> } } },
        ],
      },
    ],
  },
] satisfies RouteObject[]

export function createAppRouter() {
  const router = createBrowserRouter(routes, { basename: import.meta.env.BASE_URL })
  router.subscribe(({ location }) => {
    const path = location.pathname
    if (!['/login', '/accept-invitation', '/invitation/register', '/invitation/reactivate', '/session-expired'].some((entry) => path === entry || path === import.meta.env.BASE_URL.replace(/\/$/, '') + entry)) clearInvitation()
  })
  return router
}
