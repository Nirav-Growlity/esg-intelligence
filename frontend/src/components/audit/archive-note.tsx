import { useMutation } from '@tanstack/react-query'
import { Fragment, type ReactNode } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { auditGrowlityArchiveDownload } from '@/api/generated/audit/audit'
import type { ArchiveState, ArchiveYear } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import type { AuditSearch } from '@/lib/audit'
import { errorMessage } from '@/lib/errors'

import type { Variant } from './api'

const LINK = 'h-auto p-0 align-baseline'

interface Props {
  variant: Variant
  archive: ArchiveState | undefined
  search: AuditSearch
  onPickYear: (patch: AuditSearch) => void
}

/** Archived years of the viewed org (audit.md, Screens, archive note). */
export function ArchiveNote({ variant, archive, search, onPickYear }: Props) {
  const t = useTranslations('audit.archive')
  const download = useMutation({
    mutationFn: (id: string) => auditGrowlityArchiveDownload(id),
    onSuccess: ({ url }) => window.location.assign(url),
    onError: (error) => toast.error(errorMessage(error, t('downloadFailed'))),
  })
  if (!archive) return null

  const pick = (year: ArchiveYear) =>
    onPickYear({
      from: `${year.startYear}-04-01`,
      to: `${year.startYear + 1}-03-31`,
      page: undefined,
    })
  const yearLinks = archive.years.map((year, index) => (
    <Fragment key={year.id}>
      {index > 0 && ' · '}
      <Button variant="link" className={LINK} onClick={() => pick(year)}>
        {year.label}
      </Button>
    </Fragment>
  ))

  let message: ReactNode = null
  if (archive.notice === 'org') {
    message = t('pickOrg')
  } else if (archive.notice === 'range') {
    message = (
      <>
        {t('oneYear')} {yearLinks}
      </>
    )
  } else if (archive.showing.length) {
    // Admin Logs has no raw-file route (audit.md edge case 4); the org screen never gets the file.
    const files =
      variant === 'growlity'
        ? archive.years.filter((year) => archive.showing.includes(year.label))
        : []
    message = (
      <>
        {t('showing', { years: archive.showing.join(', ') })}
        {files.map((year) => (
          <Button
            key={year.id}
            variant="link"
            className={`${LINK} ml-3`}
            disabled={download.isPending}
            pending={download.isPending && download.variables === year.id}
            onClick={() => download.mutate(year.id)}
          >
            {t('download', { year: year.label })}
          </Button>
        ))}
      </>
    )
  } else if (search.objectId && !search.from && archive.years.length) {
    message = (
      <>
        {t('earlier')} {yearLinks}
      </>
    )
  }
  if (!message) return null
  return (
    <div role="status" className="mb-3 rounded-md border px-3 py-2 text-xs text-muted-foreground">
      {message}
    </div>
  )
}
