import { createBrowserRouter, type RouteObject } from 'react-router-dom'
import { LoadingSpinner } from '@/components/common/LoadingSpinner'
import { NavigationErrorPage, NotFoundPage } from '@/pages/RouteFeedbackPage'
import { clearInvitation } from '@/features/auth/invitationContext'
import { clearSupportToken } from '@/features/support/supportLinks'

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
        ],
      },
    ],
  },
  {
    lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).RequireAuth }),
    ErrorBoundary: NavigationErrorPage,
    HydrateFallback: LoadingSpinner,
    children: [
      {
        path: '/admin',
        lazy: async () => ({ Component: (await import('@/features/admin/Layout')).AdminLayout }),
        children: [
          { index: true, lazy: async () => ({ Component: (await import('@/features/admin/Pages')).AdminDashboard }) },
          ...['dashboard', 'requests', 'organizations', 'organizations/:id', 'users', 'users/:id', 'subscriptions',
            'transactions', 'analytics', 'system-health', 'audit-logs', 'notifications', 'settings'].map((path) => ({
              path, lazy: async () => ({ Component: (await import('@/features/admin/Pages')).AdminPage }),
            })),
        ],
      },
      {
        path: '/agent',
        lazy: async () => ({ Component: (await import('@/features/agent/AgentLayout')).AgentLayout }),
        children: [
          { index: true, lazy: async () => ({ Component: (await import('@/features/agent/Dashboard')).Dashboard }) },
          { path: 'dashboard', lazy: async () => ({ Component: (await import('@/features/agent/Dashboard')).Dashboard }) },
          { path: 'tickets', lazy: async () => ({ Component: (await import('@/features/agent/TicketList')).TicketList }) },
          { path: 'tickets/:ticketId', lazy: async () => ({ Component: (await import('@/features/agent/TicketDetail')).TicketDetail }) },
          { path: 'knowledge', lazy: async () => ({ Component: (await import('@/features/agent/WorkspacePages')).Knowledge }) },
          { path: 'activity', lazy: async () => ({ Component: (await import('@/features/agent/WorkspacePages')).Activity }) },
          { path: 'notifications', lazy: async () => ({ Component: (await import('@/features/agent/WorkspacePages')).Notifications }) },
          { path: 'settings', lazy: async () => ({ Component: (await import('@/features/agent/WorkspacePages')).Settings }) },
        ],
      },
    ],
  },
  {
    lazy: async () => ({ Component: (await import('@/features/auth/WorkspacePages')).RequireAuth }),
    ErrorBoundary: NavigationErrorPage,
    HydrateFallback: LoadingSpinner,
    children: [{
      path: '/organization',
      lazy: async () => ({ Component: (await import('@/features/organization/Layout')).OrganizationLayout }),
      children: [
        { index: true, lazy: async () => ({ Component: (await import('@/features/organization/Analytics')).Dashboard }) },
        { path: 'dashboard', lazy: async () => ({ Component: (await import('@/features/organization/Analytics')).Dashboard }) },
        { path: 'tickets', lazy: async () => ({ Component: (await import('@/features/organization/Tickets')).Tickets }) },
        { path: 'tickets/:ticketId', lazy: async () => ({ Component: (await import('@/features/organization/Tickets')).TicketDetail }) },
        { path: 'team', lazy: async () => ({ Component: (await import('@/features/organization/Team')).Team }) },
        { path: 'knowledge', lazy: async () => ({ Component: (await import('@/features/organization/Knowledge')).Knowledge }) },
        { path: 'ai-activity', lazy: async () => ({ Component: (await import('@/features/organization/AIActivity')).AIActivity }) },
        { path: 'analytics', lazy: async () => ({ Component: (await import('@/features/organization/Analytics')).Analytics }) },
        { path: 'subscription', lazy: async () => ({ Component: (await import('@/features/billing/Subscription')).SubscriptionPage }) },
        { path: 'payments', lazy: async () => ({ Component: (await import('@/features/billing/Payments')).PaymentsPage }) },
        { path: 'profile', lazy: async () => ({ Component: (await import('@/features/organization/Organization')).OrganizationProfile }) },
        { path: 'notifications', lazy: async () => ({ Component: (await import('@/features/organization/Account')).OrganizationNotifications }) },
        { path: 'settings', lazy: async () => ({ Component: (await import('@/features/organization/Account')).OrganizationSettings }) },
      ],
    }],
  },
  {
    path: '/support',
    lazy: async () => ({ Component: (await import('@/features/support/SupportLayout')).SupportLayout }),
    ErrorBoundary: NavigationErrorPage,
    HydrateFallback: LoadingSpinner,
    children: [
      { index: true, lazy: async () => ({ Component: (await import('@/features/support/DirectoryPage')).DirectoryPage }) },
      { path: 'organizations/:slug', lazy: async () => ({ Component: (await import('@/features/support/SupportForms')).OrganizationPortal }) },
      { path: ':slug', lazy: async () => ({ Component: (await import('@/features/support/SupportForms')).OrganizationPortal }) },
      { path: 'submitted', lazy: async () => ({ Component: (await import('@/features/support/SupportForms')).SubmittedPage }) },
      { path: 'recover', lazy: async () => ({ Component: (await import('@/features/support/SupportForms')).RecoveryPage }) },
      { path: 'confirm', lazy: async () => ({ Component: (await import('@/features/support/TrackingPages')).ConfirmPage }) },
      { path: 'track', lazy: async () => ({ Component: (await import('@/features/support/TrackingPages')).TrackingPage }) },
    ],
  },
] satisfies RouteObject[]

export function createAppRouter() {
  const router = createBrowserRouter(routes, { basename: import.meta.env.BASE_URL })
  router.subscribe(({ location }) => {
    const path = location.pathname
    if (!/\/support\/(confirm|track)$/.test(path)) clearSupportToken()
    if (!['/login', '/accept-invitation', '/invitation/register', '/invitation/reactivate', '/session-expired'].some((entry) => path === entry || path === import.meta.env.BASE_URL.replace(/\/$/, '') + entry)) clearInvitation()
  })
  return router
}
