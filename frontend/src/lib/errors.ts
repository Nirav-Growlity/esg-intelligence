import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'

import { ApiError } from '@/api/fetcher'

/** The server's message for a failed call, or the given text when the server gave none. */
export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.problem.detail ?? fallback
  return fallback
}

/** Puts the server's field errors under the matching inputs; true when any field matched. */
export function showFieldErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly string[],
): boolean {
  if (!(error instanceof ApiError)) return false
  let shown = false
  for (const [field, message] of Object.entries(error.fieldErrors)) {
    if (!fields.includes(field)) continue
    setError(field as Path<T>, { message }, { shouldFocus: !shown })
    shown = true
  }
  return shown
}

/** Focuses a form's field by its id. The form itself can't: a dropdown isn't registered with it. */
export function focusField(idPrefix: string, field: string) {
  document.getElementById(`${idPrefix}-${field}`)?.focus()
}
