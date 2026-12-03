import type { ReactNode } from 'react'
import { HeroBackground } from '@/components/Hero'
import { Logo } from '@/components/Logo'
import { Card } from '@/components/ui/feedback'

export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="relative isolate grid min-h-dvh content-center items-center gap-8 px-4 py-10 lg:grid-cols-2 lg:px-16">
      <HeroBackground />
      <div className="space-y-4 text-center text-white lg:text-left">
        <Logo className="text-4xl lg:text-5xl" />
        <p className="text-3xl font-extrabold text-balance lg:text-5xl">
          Entregas de comida en Panamá
        </p>
        <p className="mx-auto max-w-md text-white/90 lg:mx-0 lg:text-lg">
          Pide a tus restaurantes favoritos y sigue tu pedido minuto a minuto.
        </p>
      </div>
      <Card className="mx-auto w-full max-w-md space-y-5 p-6">
        <h1 className="text-xl font-bold">{title}</h1>
        {children}
      </Card>
    </main>
  )
}
