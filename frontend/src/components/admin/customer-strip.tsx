import { useNavigate } from '@tanstack/react-router'
import { KeyRound, LogIn, MoreHorizontal, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import { useOrgsDelete } from '@/api/generated/orgs/orgs'
import { useCustomer } from '@/components/admin/customer-context'
import { WaitingBadge } from '@/components/admin/org-badges'
import { OrgLine } from '@/components/admin/org-line'
import { OrgMark } from '@/components/admin/org-mark'
import { RequestAccessDialog } from '@/components/approvals/request-access'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { CONTEXT_SWITCH, SUPER_ADMIN } from '@/lib/access'
import { useStartLoginAs } from '@/lib/account-actions'
import { customerPath, type CustomerSection, customerSections } from '@/lib/admin/customers'
import { useSectionLabel } from '@/lib/admin/labels'
import { useOrgRow } from '@/lib/admin/orgs'
import { useRecentCustomers } from '@/lib/admin/recent'
import { isHeld, savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useSession } from '@/lib/session'
import { useRefreshUsers } from '@/lib/users'

/** Which customer this is, above each of its sections, with what can be done to all of it. */
export function CustomerStrip({ section }: { section: CustomerSection }) {
  const t = useTranslations('admin.customer')
  const to = useTranslations('admin.organizations')
  const ta = useTranslations('approvals')
  const tc = useTranslations('app.common')
  const { org, leaveFor, abandon } = useCustomer()
  const { staff } = useSession()
  const grants = staff?.grants ?? []
  const row = useOrgRow(org.id)
  const navigate = useNavigate()
  const sectionLabel = useSectionLabel()
  const waiting = useApprovalsWaitingChanges({ targetType: 'organizations' })
  const startLoginAs = useStartLoginAs()
  const [asking, setAsking] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const switches = grants.includes(CONTEXT_SWITCH)

  return (
    <header className="mb-6 grid animate-reveal gap-4 border-b pb-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-3">
        <div className="flex min-w-0 flex-[1_1_20rem] items-start gap-3">
          <OrgMark name={org.companyName} logoUrl={org.logoUrl} size="lg" />
          <div className="grid min-w-0 gap-1">
            <h1 className="text-xl font-medium tracking-[-0.01em] text-pretty [overflow-wrap:anywhere]">
              {org.companyName}
            </h1>
            <OrgLine org={org} counts={row}>
              {waiting.data?.targetIds.includes(org.id) && <WaitingBadge />}
            </OrgLine>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {switches && staff?.role !== SUPER_ADMIN && (
            <Button variant="outline" onClick={() => setAsking(true)}>
              <KeyRound data-icon="inline-start" />
              {ta('requestEditAccess')}
            </Button>
          )}
          {switches && (
            <Button variant="outline" onClick={() => leaveFor(() => startLoginAs(org.id))}>
              <LogIn data-icon="inline-start" />
              {to('manageData')}
            </Button>
          )}
          {grants.includes('organizations.delete') && (
            <DropdownMenu>
              <DropdownMenuTrigger
                render={<Button variant="ghost" size="icon" />}
                aria-label={t('actionsFor', { name: org.companyName })}
              >
                <MoreHorizontal />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-44">
                <DropdownMenuItem variant="destructive" onClick={() => setDeleting(true)}>
                  <Trash2 />
                  {tc('delete')}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>
      </div>
      <SimpleSelect
        aria-label={t('section')}
        className="md:hidden"
        value={section}
        onChange={(next) => void navigate({ to: customerPath(org.id, next as CustomerSection) })}
        options={customerSections({ role: staff?.role ?? '', grants }).map((name) => ({
          value: name,
          label: sectionLabel(name),
        }))}
      />
      <RequestAccessDialog open={asking} onOpenChange={setAsking} orgId={org.id} />
      <DeleteOrganizationDialog
        org={deleting ? org : null}
        onClose={() => setDeleting(false)}
        onDeleted={() => {
          abandon()
          return navigate({ to: '/admin/organization' })
        }}
      />
    </header>
  )
}

/** Deletes an organization with its sites and users; staff below Super Admin only ask to. */
export function DeleteOrganizationDialog({
  org,
  onClose,
  onDeleted,
}: {
  org: { id: string; orgCode: string; companyName: string } | null
  onClose: () => void
  /** Not called when the delete waits for approval. */
  onDeleted?: () => void | Promise<void>
}) {
  const t = useTranslations('admin.organizations')
  const tc = useTranslations('app.common')
  const remove = useOrgsDelete()
  const refresh = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  const forget = useRecentCustomers((state) => state.forget)
  // The words stay while the dialog closes.
  const [shown, setShown] = useState(org)
  if (org && org !== shown) setShown(org)

  const confirm = async () => {
    if (!org) return false
    try {
      // An Admin's or Admin User's delete waits for a Super Admin (202).
      const saved = await remove.mutateAsync({ data: { id: org.id, orgCode: org.orgCode } })
      toast.success(savedText(saved, t('deleted')))
      if (!isHeld(saved)) {
        forget(org.id)
        await onDeleted?.()
      }
      await Promise.all([refresh(), refreshApprovals()])
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  return (
    <ConfirmDialog
      open={org !== null}
      onOpenChange={(open) => !open && onClose()}
      title={t('deleteTitle')}
      body={t('deleteBody', { name: shown?.companyName ?? '', code: shown?.orgCode ?? '' })}
      confirmLabel={tc('delete')}
      hold
      onConfirm={confirm}
    />
  )
}

/** The strip while the customer loads, at the height of the real one. */
export function CustomerStripSkeleton() {
  return (
    <div aria-hidden className="mb-6 flex items-start gap-3 border-b pb-5">
      <Skeleton className="size-11 rounded-lg" />
      <div className="grid flex-1 gap-2.5 pt-1">
        <Skeleton className="h-5 w-72 max-w-full" />
        <Skeleton className="h-4 w-[32rem] max-w-full" />
      </div>
    </div>
  )
}
