import type { ReactNode } from 'react'
import hero from '@/assets/hero.avif'
import { cn } from '@/lib/cn'

/** Foto de fondo oscurecida para que el texto blanco encima se lea bien. */
export function HeroBackground() {
  return (
    <>
      <img src={hero} alt="" className="absolute inset-0 -z-20 size-full object-cover" />
      <div className="absolute inset-0 -z-10 bg-linear-to-r from-black/80 via-black/60 to-black/40" />
    </>
  )
}

interface HeroProps {
  title: string
  subtitle: string
  children?: ReactNode
  className?: string
}

export function Hero({ title, subtitle, children, className }: HeroProps) {
  return (
    <section
      className={cn(
        'rounded-card relative isolate flex min-h-52 flex-col justify-center gap-4 overflow-hidden px-6 py-8 text-white sm:px-10',
        className,
      )}
    >
      <HeroBackground />
      <h1 className="max-w-xl text-3xl font-extrabold text-balance sm:text-4xl">{title}</h1>
      <p className="max-w-lg text-white/90">{subtitle}</p>
      {children}
    </section>
  )
}
