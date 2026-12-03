import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { cn } from '@/lib/cn'

const button = cva(
  'rounded-control inline-flex min-h-11 items-center justify-center gap-2 px-4 text-sm font-semibold transition-colors disabled:pointer-events-none disabled:opacity-60',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-on-primary hover:bg-primary-hover',
        secondary: 'bg-primary-soft text-primary-hover hover:bg-primary-soft/70',
        outline: 'border-border bg-surface hover:bg-primary-soft border',
        ghost: 'hover:bg-primary-soft',
      },
      full: { true: 'w-full' },
    },
    defaultVariants: { variant: 'primary' },
  },
)

type ButtonProps = ComponentProps<'button'> &
  VariantProps<typeof button> & {
    /** Aplica el estilo a su hijo (por ejemplo, un enlace). */
    asChild?: boolean
  }

export function Button({ asChild, className, variant, full, type, ...props }: ButtonProps) {
  const classes = cn(button({ variant, full }), className)
  return asChild ? (
    <Slot className={classes} {...props} />
  ) : (
    <button type={type ?? 'button'} className={classes} {...props} />
  )
}
