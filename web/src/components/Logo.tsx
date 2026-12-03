import { Hamburger } from 'lucide-react'
import { cn } from '@/lib/cn'

export function Logo({ className }: { className?: string }) {
  return (
    <span role="img" aria-label="MicO" className={cn('inline-flex items-center gap-1', className)}>
      <span className="font-extrabold tracking-tight">Mic</span>
      <Hamburger aria-hidden className="size-[1.15em]" />
    </span>
  )
}
