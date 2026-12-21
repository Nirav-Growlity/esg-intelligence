import { useState } from 'react'
import { useTranslations } from 'use-intl'

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { HoldButton } from '@/components/hold-button'
import { Button } from '@/components/ui/button'

/** A confirmation, destructive unless `variant` says otherwise. `onConfirm` resolving true
 * closes the dialog. `hold` makes a really destructive one press and hold (DESIGN.md). */
export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  body,
  warning,
  confirmLabel,
  busyLabel,
  variant = 'destructive',
  hold = false,
  onConfirm,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  body?: string
  /** A second, emphasised line under the body (today's "This action cannot be undone."). */
  warning?: string
  confirmLabel: string
  busyLabel?: string
  variant?: 'destructive' | 'default'
  hold?: boolean
  onConfirm: () => Promise<boolean>
}) {
  const t = useTranslations('app.common')
  const [busy, setBusy] = useState(false)
  const confirm = async () => {
    setBusy(true)
    try {
      if (await onConfirm()) onOpenChange(false)
    } finally {
      setBusy(false)
    }
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !busy && onOpenChange(next)}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          {body && <AlertDialogDescription>{body}</AlertDialogDescription>}
          {warning && <p className="text-sm font-medium text-destructive">{warning}</p>}
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={busy}>{t('cancel')}</AlertDialogCancel>
          {hold ? (
            <HoldButton pending={busy} onConfirm={() => void confirm()}>
              {busy ? (busyLabel ?? t('deleting')) : t('holdTo', { label: confirmLabel })}
            </HoldButton>
          ) : (
            <Button variant={variant} pending={busy} onClick={() => void confirm()}>
              {busy ? (busyLabel ?? t('deleting')) : confirmLabel}
            </Button>
          )}
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
