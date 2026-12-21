/** The company logo picked in a form, and today's checks before it is sent
 * (companyLogoPolicy.ts validateCompanyLogoFile). */
export interface LogoValue {
  file: File | null
  remove: boolean
}

export const NO_LOGO_CHANGE: LogoValue = { file: null, remove: false }

// Extension: the types a browser may declare for it.
const FORMATS: Partial<Record<string, string[]>> = {
  png: ['image/png'],
  jpg: ['image/jpeg', 'image/jpg'],
  jpeg: ['image/jpeg', 'image/jpg'],
  webp: ['image/webp'],
  svg: ['image/svg+xml'],
}
const MAX_BYTES = 10 * 1024 * 1024

export const LOGO_ACCEPT =
  '.png,.jpg,.jpeg,.webp,.svg,image/png,image/jpeg,image/webp,image/svg+xml'

/** The issue code for a file refused before it is sent, or null. */
export function logoFileIssue(file: File): string | null {
  if (file.size === 0) return 'empty'
  if (file.size > MAX_BYTES) return 'too_large'
  const extension = file.name.split('.').at(-1)?.toLowerCase() ?? ''
  const types = FORMATS[extension]
  const declared = file.type.toLowerCase()
  const generic = declared === '' || declared === 'application/octet-stream'
  if (!types || (!generic && !types.includes(declared))) return 'unsupported_format'
  return null
}
