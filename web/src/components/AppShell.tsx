import type { LucideIcon } from 'lucide-react'
import { NavLink, Outlet } from 'react-router'
import { Logo } from '@/components/Logo'
import { useCartCount } from '@/features/cart/useCart'
import { cn } from '@/lib/cn'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** Muestra cuántos productos hay en el carrito. */
  cart?: boolean
}

/** Estructura común: barra superior en escritorio y barra inferior en móvil. */
export function AppShell({ items }: { items: NavItem[] }) {
  const count = useCartCount(items.some((item) => item.cart))
  return (
    <div className="min-h-dvh pb-20 sm:pb-0">
      <a
        href="#contenido"
        className="bg-surface sr-only focus:not-sr-only focus:absolute focus:z-20 focus:p-3"
      >
        Saltar al contenido
      </a>
      <header className="border-border bg-surface border-b">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Logo className="text-primary text-2xl" />
          <nav
            aria-label="Principal"
            className="border-border bg-surface fixed inset-x-0 bottom-0 z-10 border-t sm:static sm:border-0"
          >
            <ul className="flex justify-around gap-1">
              {items.map(({ to, label, icon: Icon, cart }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end
                    className={({ isActive }) =>
                      cn(
                        'rounded-control flex min-h-14 min-w-20 flex-col items-center justify-center gap-0.5 px-3 text-xs font-medium sm:min-h-11 sm:flex-row sm:gap-2 sm:text-sm',
                        isActive ? 'text-primary sm:bg-primary-soft' : 'text-muted',
                      )
                    }
                  >
                    <Icon aria-hidden className="size-5" />
                    {label}
                    {cart && count > 0 && (
                      <span
                        key={count}
                        className="bg-primary text-on-primary animate-pop rounded-full px-1.5 text-xs font-bold"
                      >
                        {count}
                      </span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      <main id="contenido" className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
      <footer className="text-muted border-border border-t px-4 py-6 text-center text-sm">
        MicO · Entregas de comida en Panamá
      </footer>
    </div>
  )
}
