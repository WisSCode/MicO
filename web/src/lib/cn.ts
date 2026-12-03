import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** Combina clases de Tailwind; la última gana cuando se contradicen. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}
