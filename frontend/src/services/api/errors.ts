import { isAxiosError } from 'axios'

const statusErrors = {
  400: 'badRequest',
  401: 'unauthenticated',
  403: 'forbidden',
  404: 'notFound',
  409: 'conflict',
  422: 'validation',
  429: 'rateLimited',
} as const

type HttpErrorKind = (typeof statusErrors)[keyof typeof statusErrors] | 'server' | 'unexpected'
export type ApiErrorKind = HttpErrorKind | 'network' | 'timeout' | 'cancelled'

export type ValidationIssue = {
  location: Array<string | number>
  type: string
}

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status?: number
  readonly code?: string
  readonly issues: ValidationIssue[]

  constructor(kind: ApiErrorKind, status?: number, code?: string, issues: ValidationIssue[] = []) {
    super(kind)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
    this.code = code
    this.issues = issues
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isIdentifier(value: unknown): value is string {
  return typeof value === 'string' && /^[a-z_][a-z0-9_.-]{0,79}$/i.test(value)
}

function validationIssues(detail: unknown): ValidationIssue[] {
  if (!Array.isArray(detail)) return []

  return detail.slice(0, 50).flatMap((issue: unknown) => {
    if (!isRecord(issue) || !isIdentifier(issue.type) || !Array.isArray(issue.loc)) return []
    if (!issue.loc.every((part: unknown) => isIdentifier(part) || (typeof part === 'number' && Number.isSafeInteger(part) && part >= 0))) return []
    return [{ location: issue.loc, type: issue.type }]
  })
}

export function normalizeApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  if (!isAxiosError<unknown>(error)) return new ApiError('unexpected')
  if (error.code === 'ERR_CANCELED') return new ApiError('cancelled')
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') return new ApiError('timeout')
  if (!error.response) return new ApiError(error.request || error.code === 'ERR_NETWORK' ? 'network' : 'unexpected')

  const { status, data } = error.response
  const detail = isRecord(data) ? data.detail : undefined
  const kind = status >= 500
    ? 'server'
    : statusErrors[status as keyof typeof statusErrors] ?? 'unexpected'
  const code = isRecord(detail) && isIdentifier(detail.code) ? detail.code : undefined
  return new ApiError(kind, status, code, status === 422 ? validationIssues(detail) : [])
}
