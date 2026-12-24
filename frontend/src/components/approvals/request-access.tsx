import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useApprovalsAccess, useApprovalsRequestAccess } from '@/api/generated/approvals/approvals'
import { useOrgsList } from '@/api/generated/orgs/orgs'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Textarea } from '@/components/ui/textarea'
import { ACCESS_HOURS, MAX_NOTE, MIN_REASON, openRequest } from '@/lib/approvals/access'
import { useRefreshApprovals } from '@/lib/approvals/held'
import { useHourOptions } from '@/lib/approvals/labels'
import { errorMessage } from '@/lib/errors'

/** Staff who log in as clients ask a Super Admin for edit access to one organization for a few
 * hours (approvals.md, `/admin/access-requests`). */
export function RequestAccessDialog({
  open,
  onOpenChange,
  orgId: preset = '',
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** The organization already chosen when it opens. */
  orgId?: string
}) {
  const t = useTranslations('approvals.access.request')
  const ta = useTranslations('approvals.access')
  const tc = useTranslations('app.common')
  const orgs = useOrgsList({ pageSize: 'all' }, { query: { enabled: open } })
  const mine = useApprovalsAccess({ view: 'mine' }, { query: { enabled: open } })
  const hourOptions = useHourOptions()
  const send = useApprovalsRequestAccess()
  const refresh = useRefreshApprovals()
  const [orgId, setOrgId] = useState(preset)
  const [hours, setHours] = useState(String(ACCESS_HOURS[0]))
  const [reason, setReason] = useState('')
  const [checked, setChecked] = useState(false)
  // Each opening is a new request, for the organization it was opened for.
  const [shown, setShown] = useState(open)
  if (open !== shown) {
    setShown(open)
    if (open) {
      setOrgId(preset)
      setHours(String(ACCESS_HOURS[0]))
      setReason('')
      setChecked(false)
    }
  }

  const running = orgId ? openRequest(mine.data?.requests ?? [], orgId) : null
  const length = reason.trim().length
  const orgProblem =
    running === 'pending'
      ? t('pendingExists')
      : running
        ? t('activeExists')
        : checked && !orgId
          ? t('organizationNeeded')
          : undefined
  const reasonProblem =
    checked && length < MIN_REASON ? t('reasonShort', { min: MIN_REASON }) : undefined
  const options = (orgs.data?.items ?? [])
    .map((org) => ({ value: org.id, label: `${org.companyName} (${org.orgCode})` }))
    .sort((a, b) => a.label.localeCompare(b.label))

  const submit = async () => {
    setChecked(true)
    if (!orgId || running || length < MIN_REASON) return
    try {
      await send.mutateAsync({ data: { orgId, reason, hours: Number(hours) } })
      toast.success(t('sent'))
      onOpenChange(false)
    } catch (error) {
      toast.error(errorMessage(error, t('unableToSend')))
    }
    await refresh()
  }

  return (
    <Dialog open={open} onOpenChange={(next) => !send.isPending && onOpenChange(next)}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t('title')}</DialogTitle>
        </DialogHeader>
        <form
          id="request-access"
          className="grid gap-4"
          noValidate
          onSubmit={(e) => {
            e.preventDefault()
            void submit()
          }}
        >
          <Field data-invalid={!!orgProblem}>
            <FieldLabel htmlFor="access-org">{t('organization')}</FieldLabel>
            <SearchSelect
              id="access-org"
              value={orgId}
              onChange={setOrgId}
              options={options}
              placeholder={t('chooseOrganization')}
              emptyText={tc('noRecord')}
              invalid={!!orgProblem}
            />
            <FieldError errors={[orgProblem ? { message: orgProblem } : undefined]} />
          </Field>
          <Field>
            <FieldLabel htmlFor="access-duration">{t('duration')}</FieldLabel>
            <SimpleSelect
              id="access-duration"
              value={hours}
              onChange={setHours}
              options={hourOptions}
            />
          </Field>
          <Field data-invalid={!!reasonProblem}>
            <FieldLabel htmlFor="access-reason">{ta('reason')}</FieldLabel>
            <Textarea
              id="access-reason"
              rows={3}
              maxLength={MAX_NOTE}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              aria-invalid={!!reasonProblem}
            />
            <FieldError errors={[reasonProblem ? { message: reasonProblem } : undefined]} />
          </Field>
        </form>
        <DialogFooter>
          <Button variant="outline" disabled={send.isPending} onClick={() => onOpenChange(false)}>
            {tc('cancel')}
          </Button>
          <Button type="submit" form="request-access" pending={send.isPending}>
            {send.isPending ? t('sending') : t('send')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
