/** A write that saved but whose mail could not be sent answers `mailSent: false`; today's
 * reply then says so instead of the usual success text (notifications.md, "Email catalog"). */
export function mailFailed(saved: unknown): boolean {
  const result =
    typeof saved === 'object' && saved !== null && 'result' in saved ? saved.result : undefined
  return (
    typeof result === 'object' &&
    result !== null &&
    'mailSent' in result &&
    result.mailSent === false
  )
}
