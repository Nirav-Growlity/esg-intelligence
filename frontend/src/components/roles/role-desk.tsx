import { Link, useBlocker } from '@tanstack/react-router'
import { ArrowLeft, Plus, ShieldCheck, X } from 'lucide-react'
import { useId, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useAccountsPlatformUsers } from '@/api/generated/accounts/accounts'
import type { PlatformUserRow } from '@/api/generated/model'
import { EmptyState } from '@/components/admin/empty-state'
import { LeaveDialog } from '@/components/admin/leave-dialog'
import { PageBar } from '@/components/admin/page-bar'
import { PageHeader } from '@/components/page-header'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useIsWide } from '@/hooks/use-wide'
import { SUPER_ADMIN } from '@/lib/access'
import { errorMessage } from '@/lib/errors'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

import { AccessReview } from './access-review'
import { AddUserDialog } from './add-user-dialog'
import { PeopleList } from './people-list'
import { PermissionGrid } from './permission-grid'
import { PersonAccess } from './person-access'
import { PersonMenu } from './person-menu'
import { useAccessDraft } from './use-access-draft'

const NOBODY: PlatformUserRow[] = []
const BAR_BUTTON = 'grow sm:grow-0'

/** Who may do what in the admin panel: every person side by side, one of them opened beside the
 * grid, and one bar that saves everyone whose access changed (ADR 0039). Without room for the
 * grid, the people are a list and each opens on their own. */
export function RoleDesk({
  personId,
  onPerson,
}: {
  personId: string | undefined
  onPerson: (id: string | undefined) => void
}) {
  const t = useTranslations('admin.roleManagement')
  const tn = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const wide = useIsWide()
  const panelId = useId()
  const staff = useSession().staff
  const grants = staff?.grants ?? []
  const isSuperAdmin = staff?.role === SUPER_ADMIN
  const canManage = grants.includes('role_management.manage')
  const users = useAccountsPlatformUsers()
  const people = users.data ?? NOBODY
  const draft = useAccessDraft(people)
  const [adding, setAdding] = useState(false)
  const [reviewing, setReviewing] = useState(false)
  const dirty = draft.count > 0
  const open = people.find(({ id }) => id === personId)

  const blocker = useBlocker({
    shouldBlockFn: ({ current, next }) =>
      dirty && next.pathname !== current.pathname && next.pathname !== '/login',
    enableBeforeUnload: () => dirty,
    withResolver: true,
  })

  // Only a Super Admin changes access, and nobody's own kind.
  const canEdit = (person: PlatformUserRow) => isSuperAdmin && person.role !== SUPER_ADMIN

  const save = async () => {
    const refused = await draft.save()
    setReviewing(false)
    if (!refused.length) toast.success(t('accessUpdated'))
    else {
      toast.error(t('notSaved', { names: refused.map(({ name }) => name).join(', ') }), {
        description: [...new Set(refused.map(({ message }) => message))].join(' '),
      })
    }
  }

  const header = (
    <PageHeader
      title={t('title')}
      actions={
        <>
          {(isSuperAdmin || grants.includes('admin_logs.view')) && (
            <Link to="/admin/admin-logs" className={buttonVariants({ variant: 'outline' })}>
              {t('adminLogs')}
            </Link>
          )}
          {canManage && (
            <Button onClick={() => setAdding(true)}>
              <Plus data-icon="inline-start" />
              {t('addUser')}
            </Button>
          )}
        </>
      }
    />
  )

  const states = users.isPending ? (
    <div aria-hidden className="grid gap-3">
      {Array.from({ length: wide ? 12 : 8 }, (_, i) => (
        <div key={i} className="flex h-8 items-center gap-6">
          <Skeleton className="h-4 w-36" />
          {wide ? (
            Array.from({ length: 8 }, (_, n) => <Skeleton key={n} className="mx-6 size-4" />)
          ) : (
            <Skeleton className="ml-auto h-4 w-16" />
          )}
        </div>
      ))}
    </div>
  ) : users.isError ? (
    <div className="grid justify-items-start gap-3">
      <p role="alert" className="text-sm text-destructive">
        {errorMessage(users.error, tc('loadFailed'))}
      </p>
      <Button variant="outline" size="sm" onClick={() => void users.refetch()}>
        {tn('tryAgain')}
      </Button>
    </div>
  ) : (
    !people.length && <EmptyState icon={ShieldCheck} title={t('empty')} />
  )

  const saveButton = (
    <Button
      className={BAR_BUTTON}
      disabled={!dirty}
      pending={draft.saving}
      onClick={() => void save()}
    >
      {draft.saving ? tc('saving') : tc('save')}
    </Button>
  )

  const bar = dirty && (
    <PageBar
      label={tn('save.region')}
      className={cn('animate-reveal', wide && 'static mx-0 mb-0 md:mx-0 lg:mx-0')}
    >
      <div className="mr-auto grid min-w-0 basis-full text-sm sm:grow sm:basis-0">
        <p className="truncate" aria-live="polite">
          <span className="font-medium tabular-nums">
            {tn('save.count', { count: draft.count })}
          </span>{' '}
          <span className="text-muted-foreground">
            {draft.changes.map(({ person }) => person.name).join(', ')}
          </span>
        </p>
        {draft.notSaved.length > 0 && (
          <p role="alert" className="text-destructive">
            {t('notSaved', { names: draft.notSaved.map(({ name }) => name).join(', ') })}
          </p>
        )}
      </div>
      <Button variant="ghost" className={BAR_BUTTON} disabled={draft.saving} onClick={draft.reset}>
        {tn('save.discard')}
      </Button>
      <Button
        variant="outline"
        className={BAR_BUTTON}
        disabled={draft.saving}
        onClick={() => setReviewing(true)}
      >
        {tn('save.review')}
      </Button>
      {saveButton}
    </PageBar>
  )

  const personPane = open && (
    <PersonAccess
      person={open}
      edits={draft.edits}
      onSet={canEdit(open) ? draft.set : undefined}
      readOnly={!canEdit(open) && !(canManage && open.role === 'admin_user')}
      actions={
        <>
          {canManage && open.role === 'admin_user' && <PersonMenu user={open} />}
          {wide && (
            <Button
              variant="ghost"
              size="icon"
              aria-label={tc('close')}
              onClick={() => onPerson(undefined)}
            >
              <X />
            </Button>
          )}
        </>
      }
    />
  )

  const dialogs = (
    <>
      <AccessReview
        open={reviewing && dirty}
        onOpenChange={setReviewing}
        draft={draft}
        action={saveButton}
      />
      {canManage && (
        <AddUserDialog open={adding} onOpenChange={setAdding} withAccess={isSuperAdmin} />
      )}
      <LeaveDialog
        open={blocker.status === 'blocked'}
        body={t('leaveBody', { count: draft.count })}
        onStay={() => blocker.reset?.()}
        onLeave={() => blocker.proceed?.()}
      />
    </>
  )

  if (!wide) {
    return (
      <>
        {open ? (
          <>
            <Link
              to="/admin/role-management"
              className={buttonVariants({
                variant: 'ghost',
                size: 'sm',
                className: 'mb-3 -ml-2.5 self-start',
              })}
            >
              <ArrowLeft data-icon="inline-start" />
              {t('title')}
            </Link>
            {personPane}
          </>
        ) : (
          <>
            {header}
            {states || <PeopleList people={people} edits={draft.edits} changed={draft.changed} />}
          </>
        )}
        {bar && <div aria-hidden className="h-6 shrink-0" />}
        {bar}
        {dialogs}
      </>
    )
  }

  return (
    // The grid scrolls on its own, so names and permissions stay in sight; the page doesn't.
    // The header is 3.25rem, and the inset frame keeps half a rem above and below it.
    <div className="-mx-8 -my-6 flex h-[calc(100svh-4.25rem)] flex-col overflow-hidden rounded-b-xl">
      <div className="border-b px-8 py-4 *:mb-0">{header}</div>
      {states ? (
        <div className="flex-1 px-8 py-6">{states}</div>
      ) : (
        <div className="relative flex min-h-0 flex-1">
          <PermissionGrid
            people={people}
            edits={draft.edits}
            canEdit={canEdit}
            openId={open?.id}
            panelId={panelId}
            onOpen={({ id }) => onPerson(id === open?.id ? undefined : id)}
            onSet={draft.set}
          />
          {open && (
            <aside
              id={panelId}
              aria-label={t('accessFor', { name: open.name })}
              className="z-30 w-88 shrink-0 overflow-y-auto overscroll-contain border-l bg-background p-5 max-xl:absolute max-xl:inset-y-0 max-xl:right-0 max-xl:shadow-lg"
            >
              {personPane}
            </aside>
          )}
        </div>
      )}
      {bar}
      {dialogs}
    </div>
  )
}
