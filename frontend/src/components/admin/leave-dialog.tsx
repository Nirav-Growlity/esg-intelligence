import { useTranslations } from 'use-intl'

import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'

/** The question before unsaved changes are lost. */
export function LeaveDialog({
  open,
  body,
  onStay,
  onLeave,
}: {
  open: boolean
  body: string
  onStay: () => void
  onLeave: () => void
}) {
  const t = useTranslations('admin.customer.leave')
  return (
    <AlertDialog open={open} onOpenChange={(next) => !next && onStay()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t('title')}</AlertDialogTitle>
          <AlertDialogDescription>{body}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter className="sm:justify-between">
          <Button variant="destructive" onClick={onLeave}>
            {t('discard')}
          </Button>
          <Button onClick={onStay}>{t('keep')}</Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
