import { Bike, ClipboardList, House, ShoppingBag, Store, User } from 'lucide-react'
import type { ReactNode } from 'react'
import type { RouteObject } from 'react-router'
import type { MeRoleEnum } from '@/api/generated/model'
import { AppShell, type NavItem } from '@/components/AppShell'
import { Spinner } from '@/components/ui/feedback'
import { VerifyEmailPage } from '@/features/auth/VerifyEmailPage'
import { CartPage } from '@/features/cart/CartPage'
import { CourierHomePage } from '@/features/courier/CourierHomePage'
import { MerchantsPage } from '@/features/customer/MerchantsPage'
import { StorePage } from '@/features/customer/StorePage'
import { StoresPage } from '@/features/merchant/StoresPage'
import { OrderPage } from '@/features/orders/OrderPage'
import { OrdersPage } from '@/features/orders/OrdersPage'
import { ProfilePage } from '@/features/profile/ProfilePage'
import { GuestOnly, HomeRedirect, RequireRole, SessionGate } from './guards'
import { HOME_BY_ROLE } from './paths'
import { AdminInfoPage, CrashPage, NotFoundPage } from './StatusPages'

const CUSTOMER_ROUTES: RouteObject[] = [
  { path: 'comercios/:slug', element: <StorePage /> },
  { path: 'carrito', element: <CartPage /> },
  { path: 'pedidos/:id', element: <OrderPage /> },
]

/** Sección privada de un rol: su inicio, sus pedidos y su perfil. */
function section(role: MeRoleEnum, home: Omit<NavItem, 'to'>, page: ReactNode): RouteObject {
  const base = HOME_BY_ROLE[role]
  const items: NavItem[] = [
    { to: base, ...home },
    { to: `${base}/pedidos`, label: 'Pedidos', icon: ClipboardList },
    { to: `${base}/perfil`, label: 'Perfil', icon: User },
  ]
  if (role === 'customer') {
    items.splice(1, 0, { to: `${base}/carrito`, label: 'Carrito', icon: ShoppingBag, cart: true })
  }
  return {
    element: <RequireRole allow={role} />,
    children: [
      {
        path: base,
        element: <AppShell items={items} />,
        children: [
          { index: true, element: page },
          { path: 'pedidos', element: <OrdersPage /> },
          { path: 'perfil', element: <ProfilePage /> },
          ...(role === 'customer' ? CUSTOMER_ROUTES : []),
        ],
      },
    ],
  }
}

export const routes: RouteObject[] = [
  {
    element: <SessionGate />,
    errorElement: <CrashPage />,
    hydrateFallbackElement: <Spinner />,
    children: [
      { path: '/', element: <HomeRedirect /> },
      {
        element: <GuestOnly />,
        children: [
          // Cargan aparte: traen la validación de formularios, que el resto no usa
          {
            path: '/login',
            lazy: async () => ({
              Component: (await import('@/features/auth/LoginPage')).LoginPage,
            }),
          },
          {
            path: '/registro',
            lazy: async () => ({
              Component: (await import('@/features/auth/RegisterPage')).RegisterPage,
            }),
          },
        ],
      },
      { path: '/verificar-correo', element: <VerifyEmailPage /> },
      section('customer', { label: 'Inicio', icon: House }, <MerchantsPage />),
      section('merchant', { label: 'Comercios', icon: Store }, <StoresPage />),
      section('courier', { label: 'Reparto', icon: Bike }, <CourierHomePage />),
      {
        element: <RequireRole allow="admin" />,
        children: [{ path: HOME_BY_ROLE.admin, element: <AdminInfoPage /> }],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
