import { useQueryClient } from '@tanstack/react-query'
import { useBlocker, useNavigate, useRouterState } from '@tanstack/react-router'
import { type ReactNode, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import type { OrgDetail } from '@/api/generated/model'
import {
  getOrgsDetailQueryKey,
  getOrgsFeatureMatrixQueryKey,
  useOrgsUpdate,
} from '@/api/generated/orgs/orgs'
import {
  CustomerContext,
  type CustomerEditor,
  type EditBlock,
} from '@/components/admin/customer-context'
import { LeaveDialog } from '@/components/admin/leave-dialog'
import { PageBar } from '@/components/admin/page-bar'
import { ReviewDialog } from '@/components/admin/review-dialog'
import { type OrgErrors, useOrgDraft } from '@/components/admin/use-org-draft'
import { Button } from '@/components/ui/button'
import { SUPER_ADMIN } from '@/lib/access'
import { customerAt, customerPath, readsFeatures } from '@/lib/admin/customers'
import {
  blockOf,
  editPayload,
  initialValues,
  ORG_FIELDS,
  type OrgField,
  firstRefused,
} from '@/lib/admin/org-edits'
import { savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useSession } from '@/lib/session'
import { useRefreshUsers } from '@/lib/users'

// On phones the count takes a line of its own and the buttons fill the next.
const BAR_BUTTON = 'grow sm:grow-0'

const sectionOf = (block: EditBlock) => (block === 'subscription' ? 'plan' : 'details')

/** Holds one organization's unsaved changes while its sections change, with the bar that saves
 * them and the question before they are lost. Keyed by organization. */
export function CustomerEditorProvider({ org, children }: { org: OrgDetail; children: ReactNode }) {
  const t = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const to = useTranslations('admin.organizations')
  const ts = useTranslations('app.orgSettings')
  const { staff } = useSession()
  const grants = staff?.grants ?? []
  const holds = staff?.role !== SUPER_ADMIN
  const canEdit = grants.includes('organizations.update')
  const waitingChanges = useApprovalsWaitingChanges({ targetType: 'organizations' })
  const waiting = holds && !!waitingChanges.data?.targetIds.includes(org.id)

  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const refreshUsers = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  const update = useOrgsUpdate()

  const draft = useOrgDraft(initialValues(org), { orgId: org.id, features: readsFeatures(grants) })
  const [open, setOpen] = useState<ReadonlySet<EditBlock>>(new Set())
  const [focus, setFocus] = useState<OrgField | null>(null)
  const [checkingLogo, setCheckingLogo] = useState(false)
  const [reviewing, setReviewing] = useState(false)
  const [pendingLeave, setPendingLeave] = useState<(() => void | Promise<void>) | null>(null)
  // Set once the person agreed to lose the changes, or there is nothing left to lose.
  const leaving = useRef(false)
  const dirty = draft.count > 0

  const blocker = useBlocker({
    shouldBlockFn: ({ next }) =>
      dirty &&
      !leaving.current &&
      next.pathname !== '/login' &&
      customerAt(next.pathname)?.orgId !== org.id,
    enableBeforeUnload: () => dirty && !leaving.current,
    withResolver: true,
  })

  const edit = (block: EditBlock) => setOpen((now) => new Set(now).add(block))
  const show = (block: EditBlock) => {
    edit(block)
    const section = sectionOf(block)
    if (customerAt(pathname)?.section !== section) {
      void navigate({ to: customerPath(org.id, section) })
    }
  }
  const discard = () => {
    draft.reset()
    setOpen(new Set())
  }

  const save = async () => {
    try {
      const saved = await update.mutateAsync({
        data: {
          payload: JSON.stringify(
            editPayload(org, draft.values, {
              states: draft.features.states,
              removeLogo: draft.logo.remove,
            }),
          ),
          file: draft.logo.file ?? undefined,
        },
      })
      // Admin and Admin User changes wait for a Super Admin (202).
      toast.success(savedText(saved, to('updated')))
      // The new values are in before the edits over them go, so nothing flashes back.
      await Promise.all([
        refreshUsers(),
        refreshApprovals(),
        ...[getOrgsDetailQueryKey(org.id), getOrgsFeatureMatrixQueryKey(), ['audit']].map(
          (queryKey) => queryClient.invalidateQueries({ queryKey }),
        ),
      ])
      draft.settle()
      setOpen(new Set())
      setReviewing(false)
    } catch (error) {
      const refused = error instanceof ApiError ? error.fieldErrors : {}
      const errors: OrgErrors = Object.fromEntries(
        ORG_FIELDS.filter((field) => refused[field]).map((field) => [
          field,
          { message: refused[field] },
        ]),
      )
      const first = firstRefused(ORG_FIELDS, errors)
      if (!first && !refused.logo) {
        toast.error(errorMessage(error, tc('somethingWrong')))
        return
      }
      draft.refuse(errors, refused.logo)
      setReviewing(false)
      if (first) {
        for (const field of ORG_FIELDS) if (errors[field]) edit(blockOf(field))
        show(blockOf(first))
        setFocus(first)
        toast.error(draft.values[first] === '' ? ts('fieldsRequired') : refused[first])
      } else {
        show('logo')
        toast.error(refused.logo)
      }
    }
  }

  const saving = update.isPending
  const { ready, failed, retry } = draft.features
  const editor: CustomerEditor = {
    org,
    draft,
    canEdit,
    waiting,
    open,
    edit,
    onCheckingLogo: setCheckingLogo,
    focus,
    focused: () => setFocus(null),
    leaveFor: (action) => {
      if (dirty) setPendingLeave(() => action)
      else void action()
    },
    abandon: () => {
      leaving.current = true
    },
  }

  return (
    <CustomerContext value={editor}>
      {children}
      {(dirty || open.size > 0) && (
        <PageBar label={t('save.region')} className="animate-reveal">
          <p
            className="mr-auto basis-full text-sm font-medium tabular-nums sm:basis-auto"
            aria-live="polite"
          >
            {dirty ? t('save.count', { count: draft.count }) : t('save.none')}
          </p>
          {dirty && failed && !ready && (
            <>
              <p role="alert" className="text-sm text-destructive">
                {t('save.featuresFailed')}
              </p>
              <Button variant="outline" className={BAR_BUTTON} onClick={retry}>
                {t('tryAgain')}
              </Button>
            </>
          )}
          <Button variant="ghost" className={BAR_BUTTON} disabled={saving} onClick={discard}>
            {dirty ? t('save.discard') : tc('cancel')}
          </Button>
          {dirty && (
            <Button
              variant="outline"
              className={BAR_BUTTON}
              disabled={saving}
              onClick={() => setReviewing(true)}
            >
              {t('save.review')}
            </Button>
          )}
          <SaveButton
            className={BAR_BUTTON}
            holds={holds}
            saving={saving}
            disabled={!dirty || checkingLogo || !ready}
            onSave={() => void save()}
          />
        </PageBar>
      )}
      <ReviewDialog
        open={reviewing && dirty}
        onOpenChange={setReviewing}
        org={org}
        draft={draft}
        action={
          <SaveButton
            holds={holds}
            saving={saving}
            disabled={checkingLogo || !ready}
            onSave={() => void save()}
          />
        }
      />
      <LeaveDialog
        open={blocker.status === 'blocked' || pendingLeave !== null}
        body={t('leave.body', { count: draft.count, name: org.companyName })}
        onStay={() => {
          blocker.reset?.()
          setPendingLeave(null)
        }}
        onLeave={() => {
          leaving.current = true
          if (blocker.status === 'blocked') blocker.proceed()
          else {
            // An action that fails leaves the page, and its changes, where they were.
            void Promise.resolve(pendingLeave?.()).finally(() => {
              leaving.current = false
            })
          }
          setPendingLeave(null)
        }}
      />
    </CustomerContext>
  )
}

function SaveButton({
  className,
  holds,
  saving,
  disabled,
  onSave,
}: {
  className?: string
  holds: boolean
  saving: boolean
  disabled: boolean
  onSave: () => void
}) {
  const t = useTranslations('admin.customer.save')
  const tc = useTranslations('app.common')
  const idle = holds ? t('sendForApproval') : tc('save')
  const busy = holds ? t('sending') : tc('saving')
  return (
    <Button className={className} disabled={disabled} pending={saving} onClick={onSave}>
      {saving ? busy : idle}
    </Button>
  )
}
