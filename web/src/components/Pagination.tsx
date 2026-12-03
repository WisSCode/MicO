import { Button } from './ui/button'

interface PaginationProps {
  page: number
  hasPrevious: boolean
  hasNext: boolean
  onChange: (page: number) => void
}

export function Pagination({ page, hasPrevious, hasNext, onChange }: PaginationProps) {
  if (!hasPrevious && !hasNext) return null
  return (
    <nav aria-label="Paginación" className="flex items-center justify-center gap-3">
      <Button
        variant="outline"
        disabled={!hasPrevious}
        onClick={() => {
          onChange(page - 1)
        }}
      >
        Anterior
      </Button>
      <span className="text-muted text-sm">Página {page}</span>
      <Button
        variant="outline"
        disabled={!hasNext}
        onClick={() => {
          onChange(page + 1)
        }}
      >
        Siguiente
      </Button>
    </nav>
  )
}
