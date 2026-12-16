import { Loader2, Lock, LockOpen, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import type { SiteRow } from '@/api/generated/model'
import { useSitesDelete, useSitesLock, useSitesUnlock } from '@/api/generated/sites/sites'
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Field, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { isHeld, savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useRefreshSites } from '@/lib/sites'

const PHRASE = 'DELETE'

/** Two steps, as today: confirm the site, then type DELETE (case-sensitive). */
export function DeleteSiteDialog({
  site,
  orgId,
  orgCode,
  onClose,
}: {
  site: SiteRow | null
  orgId?: string
  orgCode?: string
  onClose: () => void
}) {
  const t = useTranslations('sites')
  const tc = useTranslations('app.common')
  const remove = useSitesDelete()
  const refresh = useRefreshSites()
  const refreshApprovals = useRefreshApprovals()
  const [step, setStep] = useState<1 | 2>(1)
  const [phrase, setPhrase] = useState('')
  const busy = remove.isPending
  const name = site ? site.name || site.siteCode : ''

  const close = () => {
    if (busy) return
    setStep(1)
    setPhrase('')
    onClose()
  }

  const confirm = async () => {
    if (!site) return
    try {
      const saved = await remove.mutateAsync({
        data: { siteId: site.id, siteCode: site.siteCode, orgId, orgCode },
      })
      toast.success(savedText(saved, t('deleted')))
      await Promise.all([refresh(orgId), refreshApprovals()])
      close()
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    }
  }

  return (
    <AlertDialog open={site !== null} onOpenChange={(open) => !open && close()}>
      <AlertDialogContent>
        {step === 1 ? (
          <>
            <AlertDialogHeader>
              <AlertDialogTitle>{t('delete.title')}</AlertDialogTitle>
              <AlertDialogDescription>{t('delete.question')}</AlertDialogDescription>
            </AlertDialogHeader>
            <div className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2.5">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{name}</p>
                <p className="text-xs text-muted-foreground">{site?.siteCode}</p>
              </div>
              <Badge variant="destructive">{t('delete.toBeDeleted')}</Badge>
            </div>
            <Alert variant="destructive">
              <TriangleAlert />
              <AlertDescription>{t('delete.warning')}</AlertDescription>
            </Alert>
            <AlertDialogFooter>
              <Button variant="outline" onClick={close}>
                {tc('cancel')}
              </Button>
              <Button variant="destructive" onClick={() => setStep(2)}>
                {tc('delete')}
              </Button>
            </AlertDialogFooter>
          </>
        ) : (
          <>
            <AlertDialogHeader>
              <AlertDialogTitle>{t('delete.confirmTitle')}</AlertDialogTitle>
              <AlertDialogDescription>{t('delete.final', { name })}</AlertDialogDescription>
            </AlertDialogHeader>
            <Field>
              <FieldLabel htmlFor="delete-phrase">{t('delete.phraseLabel')}</FieldLabel>
              <Input
                id="delete-phrase"
                autoComplete="off"
                placeholder={t('delete.phrasePlaceholder')}
                value={phrase}
                onChange={(e) => setPhrase(e.target.value)}
              />
            </Field>
            <AlertDialogFooter>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => {
                  setStep(1)
                  setPhrase('')
                }}
              >
                {tc('cancel')}
              </Button>
              <Button
                variant="destructive"
                disabled={busy || phrase.trim() !== PHRASE}
                onClick={() => void confirm()}
              >
                {busy && <Loader2 className="animate-spin" data-icon="inline-start" />}
                {t('delete.confirm')}
              </Button>
            </AlertDialogFooter>
          </>
        )}
      </AlertDialogContent>
    </AlertDialog>
  )
}

/** Growlity's lock and unlock, one site at a time (staff only). */
export function LockSiteDialog({
  site,
  orgId,
  onClose,
}: {
  site: SiteRow | null
  orgId: string
  onClose: () => void
}) {
  const t = useTranslations('sites.lock')
  const tc = useTranslations('app.common')
  const lock = useSitesLock()
  const unlock = useSitesUnlock()
  const refresh = useRefreshSites()
  const refreshApprovals = useRefreshApprovals()
  const locking = site?.status !== 'locked'
  const busy = lock.isPending || unlock.isPending

  const confirm = async () => {
    if (!site) return
    try {
      // Admin and Admin User changes wait for a Super Admin (202).
      if (locking) {
        const saved = await lock.mutateAsync({ data: { siteIds: [site.id], orgId } })
        toast.success(isHeld(saved) ? saved.detail : t('locked', { count: saved.result.locked }))
      } else {
        const saved = await unlock.mutateAsync({ data: { siteId: site.id, orgId } })
        toast.success(savedText(saved, t('unlocked')))
      }
      await Promise.all([refresh(orgId), refreshApprovals()])
      onClose()
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    }
  }

  return (
    <AlertDialog open={site !== null} onOpenChange={(open) => !open && !busy && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>
            {locking ? t('lockTitle') : t('unlockTitle')}: {site?.name}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {locking ? t('lockBody') : t('unlockBody')}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <Button variant="outline" disabled={busy} onClick={onClose}>
            {tc('cancel')}
          </Button>
          <Button disabled={busy} onClick={() => void confirm()}>
            {busy ? (
              <Loader2 className="animate-spin" data-icon="inline-start" />
            ) : locking ? (
              <Lock data-icon="inline-start" />
            ) : (
              <LockOpen data-icon="inline-start" />
            )}
            {locking ? t('lock') : t('unlock')}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
