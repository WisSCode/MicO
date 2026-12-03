/** Error de la API en formato RFC 7807 (`application/problem+json`). */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: Record<string, string[]>

  constructor(status: number, code: string, detail: string, fields: Record<string, string[]> = {}) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

interface Problem {
  code?: string
  detail?: string
  errors?: Record<string, string[]>
}

export async function toApiError(response: Response): Promise<ApiError> {
  const problem = (await response.json().catch(() => ({}))) as Problem
  const detail =
    response.status === 429
      ? 'Demasiados intentos. Espera un momento y vuelve a probar.'
      : (problem.detail ?? 'No pudimos completar la operación.')
  return new ApiError(response.status, problem.code ?? 'error', detail, problem.errors)
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : 'No pudimos conectar con el servidor. Revisa tu conexión.'
}
