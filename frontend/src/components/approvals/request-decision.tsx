import { useQueryClient } from '@tanstack/react-query'
import { Check, X } from 'lucide-react'
import { useId, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  getApprovalsChangeQueryKey,
  useApprovalsDecideAccess,
  useApprovalsDecideChange,
} from '@/api/generated/approvals/approvals'
import { getOrgsDetailQueryKey, getOrgsFeatureMatrixQueryKey } from '@/api/generated/orgs/orgs'
import { getSitesOfOrgQueryKey } from '@/api/generated/sites/sites'
import { HoldButton } from '@/components/hold-button'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Textarea } from '@/components/ui/textarea'
import { MAX_NOTE, startingHours } from '@/lib/approvals/access'
import { useRefreshApprovals } from '@/lib/approvals/held'
import { useHourOptions } from '@/lib/approvals/labels'
import { type ApprovalItem, decidable } from '@/lib/approvals/requests'
import { errorMessage } from '@/lib/errors'
import { mailFailed } from '@/lib/mail'
import { useRefreshUsers } from '@/lib/users'
import { cn } from '@/lib/utils'

type Decision = 'approve' | 'reject' | 'revoke'

/** The Super Admin's answer to one request: a note, then Reject or Approve; for running access,
 * Revoke. Reject asks for its note when there is none. Key it by the request. */
export function RequestDecision({
  item,
  onDecided,
  className,
}: {
  item: ApprovalItem
  /** Called once the decision is saved, before the lists are asked again. */
  onDecided?: () => void
  className?: string
}) {
  const t = useTranslations('approvals')
  const tc = useTranslations('app.common')
  const tu = useTranslations('app.users')
  const id = useId()
  const queryClient = useQueryClient()
  const refreshApprovals = useRefreshApprovals()
  const refreshUsers = useRefreshUsers()
  const hourOptions = useHourOptions()
  const decideChange = useApprovalsDecideChange()
  const decideAccess = useApprovalsDecideAccess()
  const noteBox = useRef<HTMLTextAreaElement>(null)
  const [note, setNote] = useState('')
  const [noteMissing, setNoteMissing] = useState(false)
  const [hours, setHours] = useState(
    String(item.kind === 'access' ? startingHours(item.row.requestedHours) : 0),
  )
  const [deciding, setDeciding] = useState<Decision | null>(null)
  const can = decidable(item)
  if (!can) return null

  const sendChange = async (decision: 'approve' | 'reject') => {
    const saved = await decideChange.mutateAsync({
      data: {
        id: item.id,
        decision,
        note: decision === 'reject' || note.trim() ? note : undefined,
      },
    })
    // Of the held changes, only "Add user" sends a mail (its invitation).
    if (mailFailed(saved)) toast.warning(tu('createdMailFailed'))
    else toast.success(decision === 'approve' ? t('changes.approved') : t('changes.rejected'))
  }

  const sendAccess = async (decision: Decision) => {
    await decideAccess.mutateAsync({
      data: {
        id: item.id,
        decision,
        hours: decision === 'approve' ? Number(hours) : undefined,
        note: note.trim() || undefined,
      },
    })
    toast.success(
      { approve: t('access.approved'), reject: t('access.rejected'), revoke: t('access.revoked') }[
        decision
      ],
    )
  }

  const submit = async (decision: Decision) => {
    if (decision === 'reject' && !note.trim()) {
      setNoteMissing(true)
      noteBox.current?.focus()
      return
    }
    setDeciding(decision)
    try {
      if (item.kind === 'access') await sendAccess(decision)
      else if (decision !== 'revoke') await sendChange(decision)
      onDecided?.()
    } catch (error) {
      const fallback = item.kind === 'access' ? t('access.unableToSave') : t('changes.unableToSave')
      toast.error(errorMessage(error, fallback))
    } finally {
      // A failed approve keeps the request pending with its reason, and an approved one changed
      // the record it was about; show both.
      await Promise.all([
        refreshApprovals(),
        refreshUsers(),
        ...[
          getApprovalsChangeQueryKey(item.id),
          ...(item.orgId
            ? [
                getOrgsDetailQueryKey(item.orgId),
                getOrgsFeatureMatrixQueryKey(),
                getSitesOfOrgQueryKey(item.orgId),
              ]
            : []),
          ['audit'],
        ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
      ])
      setDeciding(null)
    }
  }

  const saving = deciding !== null
  return (
    <div className={cn('flex flex-wrap items-end gap-3', className)}>
      {item.kind === 'access' && can === 'decide' && (
        <Field className="w-full sm:w-40">
          <FieldLabel htmlFor={`${id}-hours`}>{t('access.giveAccessFor')}</FieldLabel>
          <SimpleSelect
            id={`${id}-hours`}
            value={hours}
            onChange={setHours}
            options={hourOptions}
          />
        </Field>
      )}
      <Field data-invalid={noteMissing} className="min-w-56 flex-1">
        <FieldLabel htmlFor={`${id}-note`}>{t('desk.note')}</FieldLabel>
        <Textarea
          id={`${id}-note`}
          ref={noteBox}
          rows={1}
          maxLength={MAX_NOTE}
          value={note}
          onChange={(e) => {
            setNote(e.target.value)
            setNoteMissing(false)
          }}
          aria-invalid={noteMissing}
          className="min-h-8 py-1.25"
        />
        <FieldError errors={[noteMissing ? { message: t('desk.noteRequired') } : undefined]} />
      </Field>
      <div className="ml-auto flex items-center gap-4">
        {can === 'revoke' ? (
          <HoldButton pending={saving} onConfirm={() => void submit('revoke')}>
            {tc('holdTo', { label: t('access.revoke') })}
          </HoldButton>
        ) : (
          <>
            <Button
              variant="destructive"
              disabled={saving}
              pending={deciding === 'reject'}
              onClick={() => void submit('reject')}
            >
              <X data-icon="inline-start" />
              {item.kind === 'access' ? t('access.reject') : t('changes.reject')}
            </Button>
            <Button
              disabled={saving}
              pending={deciding === 'approve'}
              onClick={() => void submit('approve')}
            >
              <Check data-icon="inline-start" />
              {item.kind === 'access'
                ? t('access.approve')
                : deciding === 'approve'
                  ? t('changes.applying')
                  : t('changes.approve')}
            </Button>
          </>
        )}
      </div>
    </div>
  )
}
