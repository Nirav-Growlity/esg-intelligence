import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldLabel } from '@/components/ui/field'
import { Textarea } from '@/components/ui/textarea'
import { type Decision, MAX_REASON } from '@/lib/approvals/queue'

/** The reason a GHG decision is saved with: required, at most 1000 characters. `onConfirm`
 * resolving true closes the dialog; on false it stays open with the text. */
export function DecisionDialog({
  decision,
  count,
  onClose,
  onConfirm,
}: {
  decision: Decision | null
  count: number
  onClose: () => void
  onConfirm: (reason: string) => Promise<boolean>
}) {
  const t = useTranslations('approvals.ghg.dialog')
  const tc = useTranslations('app.common')
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const approve = decision === 'approve'

  const close = () => {
    if (saving) return
    setReason('')
    onClose()
  }

  const confirm = async () => {
    setSaving(true)
    try {
      if (await onConfirm(reason.trim())) setReason('')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={decision !== null} onOpenChange={(open) => !open && close()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{approve ? t('approveTitle') : t('rejectTitle')}</DialogTitle>
        </DialogHeader>
        <Field>
          <FieldLabel htmlFor="approval-reason">
            {approve ? t('commentLabel') : t('reasonLabel')}
          </FieldLabel>
          <Textarea
            id="approval-reason"
            rows={4}
            maxLength={MAX_REASON}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </Field>
        <DialogFooter>
          <Button variant="outline" disabled={saving} onClick={close}>
            {tc('cancel')}
          </Button>
          <Button
            variant={approve ? 'default' : 'destructive'}
            disabled={!reason.trim()}
            pending={saving}
            onClick={() => void confirm()}
          >
            {saving
              ? t('saving')
              : approve
                ? t('confirmApprove', { count })
                : t('confirmReject', { count })}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** A remark or a decision comment in full. */
export function TextDialog({
  text,
  onClose,
}: {
  text: { title: string; content: string } | null
  onClose: () => void
}) {
  const tc = useTranslations('app.common')
  return (
    <Dialog open={text !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{text?.title}</DialogTitle>
        </DialogHeader>
        <div className="max-h-[60svh] overflow-y-auto text-sm break-words whitespace-pre-wrap">
          {text?.content}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {tc('close')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
