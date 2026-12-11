import type { ReactNode } from 'react'
import { Outlet, type RouteObject } from 'react-router'

import { GuestOnly, RequireAuth, RequirePortal, RequireRole } from '@/features/auth/RequireAuth'
import { AppLayout } from '@/layouts/AppLayout'
import { PortalLayout } from '@/layouts/PortalLayout'
import { AcceptInvitationPage } from '@/pages/auth/AcceptInvitationPage'
import { ForgotPasswordPage } from '@/pages/auth/ForgotPasswordPage'
import { LoginPage } from '@/pages/auth/LoginPage'
import { RegisterPage } from '@/pages/auth/RegisterPage'
import { ResetPasswordPage } from '@/pages/auth/ResetPasswordPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import type { Role } from '@/types/auth'

const guest = (element: ReactNode) => <GuestOnly>{element}</GuestOnly>
const onlyFor = (roles: Role[]) => (
  <RequireRole roles={roles}>
    <Outlet />
  </RequireRole>
)

// Each work area is a separate JS chunk, loaded when the user opens it.
const shipments = () => import('@/pages/shipments')
const warehouse = () => import('@/pages/warehouse')
const trips = () => import('@/pages/trips')
const customers = () => import('@/pages/customers')
const documents = () => import('@/pages/documents')
const portal = () => import('@/pages/portal')
const notifications = () => import('@/pages/notifications/NotificationsPage')
const page = <M,>(load: () => Promise<M>, pick: (module: M) => RouteObject['Component']) => ({
  lazy: async () => ({ Component: pick(await load()) }),
})

export const routes: RouteObject[] = [
  { path: '/login', element: guest(<LoginPage />) },
  { path: '/register', element: guest(<RegisterPage />) },
  { path: '/forgot-password', element: guest(<ForgotPasswordPage />) },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  { path: '/invite/:token', element: <AcceptInvitationPage /> },
  // Public tracking page: no login, the random token in the URL is the only key.
  { path: '/t/:token', ...page(() => import('@/pages/tracking/PublicTrackingPage'), (m) => m.PublicTrackingPage) },
  {
    path: '/portal',
    element: (
      <RequirePortal>
        <PortalLayout />
      </RequirePortal>
    ),
    children: [
      { index: true, ...page(portal, (m) => m.PortalShipmentsPage) },
      { path: 'shipments/:trackingNumber', ...page(portal, (m) => m.PortalShipmentPage) },
      { path: 'notifications', ...page(notifications, (m) => m.NotificationsPage) },
    ],
  },
  {
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, ...page(() => import('@/pages/dashboard/DashboardPage'), (m) => m.DashboardPage) },
      {
        path: 'analytics',
        element: onlyFor(['OWNER', 'MANAGER']),
        children: [{ index: true, ...page(() => import('@/pages/analytics/AnalyticsPage'), (m) => m.AnalyticsPage) }],
      },
      { path: 'notifications', ...page(notifications, (m) => m.NotificationsPage) },
      { path: 'shipments', ...page(shipments, (m) => m.ShipmentsPage) },
      { path: 'shipments/new', ...page(shipments, (m) => m.ShipmentFormPage) },
      { path: 'shipments/:id', ...page(shipments, (m) => m.ShipmentDetailPage) },
      { path: 'shipments/:id/edit', ...page(shipments, (m) => m.ShipmentFormPage) },
      { path: 'warehouse', ...page(warehouse, (m) => m.WarehousePage) },
      {
        path: 'warehouse/locations',
        element: onlyFor(['OWNER', 'MANAGER']),
        children: [{ index: true, ...page(warehouse, (m) => m.LocationsPage) }],
      },
      { path: 'trips', ...page(trips, (m) => m.TripsPage) },
      { path: 'trips/new', ...page(trips, (m) => m.TripFormPage) },
      { path: 'trips/:id', ...page(trips, (m) => m.TripDetailPage) },
      { path: 'trips/:id/edit', ...page(trips, (m) => m.TripFormPage) },
      {
        path: 'documents',
        element: onlyFor(['OWNER', 'MANAGER', 'DISPATCHER']),
        children: [
          { index: true, ...page(documents, (m) => m.DocumentsPage) },
          { path: ':id', ...page(documents, (m) => m.DocumentReviewPage) },
        ],
      },
      { path: 'customers', ...page(customers, (m) => m.CustomersPage) },
      { path: 'customers/:id', ...page(customers, (m) => m.CustomerDetailPage) },
      {
        path: 'team',
        element: onlyFor(['OWNER', 'MANAGER']),
        children: [{ index: true, ...page(() => import('@/pages/TeamPage'), (m) => m.TeamPage) }],
      },
      {
        path: 'audit',
        element: onlyFor(['OWNER']),
        children: [{ index: true, ...page(() => import('@/pages/audit/AuditPage'), (m) => m.AuditPage) }],
      },
      {
        path: 'subscription',
        element: onlyFor(['OWNER']),
        children: [{ index: true, ...page(() => import('@/pages/billing/SubscriptionPage'), (m) => m.SubscriptionPage) }],
      },
      { path: 'system', ...page(() => import('@/pages/SystemStatusPage'), (m) => m.SystemStatusPage) },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
]
