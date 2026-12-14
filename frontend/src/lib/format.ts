import { useFormatter } from 'use-intl'

/** Dates in the reader's locale and time zone. */
export function useFormatDate() {
  const format = useFormatter()
  return (iso: string | null | undefined, withTime = false) =>
    iso
      ? format.dateTime(
          new Date(iso),
          withTime ? { dateStyle: 'medium', timeStyle: 'short' } : { dateStyle: 'medium' },
        )
      : ''
}
