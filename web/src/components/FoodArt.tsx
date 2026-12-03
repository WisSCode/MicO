import { cn } from '@/lib/cn'
import { foodLook } from '@/lib/food'

interface FoodArtProps {
  name: string
  image?: string | null | undefined
  className?: string
}

export function FoodArt({ name, image, className }: FoodArtProps) {
  const { emoji, gradient } = foodLook(name)
  return (
    <div
      aria-hidden
      className={cn(
        'flex items-center justify-center overflow-hidden bg-linear-to-br text-5xl',
        gradient,
        className,
      )}
    >
      {image ? (
        <img
          src={image}
          alt=""
          className="size-full object-cover transition-transform duration-500 motion-safe:group-hover:scale-110"
        />
      ) : (
        <span className="drop-shadow-md transition-transform duration-300 motion-safe:group-hover:scale-125 motion-safe:group-hover:-rotate-6">
          {emoji}
        </span>
      )}
    </div>
  )
}
