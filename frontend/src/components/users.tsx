import { zodResolver } from '@hookform/resolvers/zod'
import { Link } from '@tanstack/react-router'
import { MailPlus, MoreHorizontal, Pencil, Trash2 } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import { useAccountsResendInvite } from '@/api/generated/accounts/accounts'
import type { UserRow } from '@/api/generated/model'
import { useUsersCreate, useUsersDelete, useUsersUpdate } from '@/api/generated/users/users'
import { Breakable } from '@/components/admin/breakable'
import { WaitingBadge } from '@/components/admin/org-badges'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PersonAvatar } from '@/components/person-avatar'
import { SearchSelect } from '@/components/search-select'
import { type Option, SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { mailFailed } from '@/lib/mail'
import { useRefreshUsers } from '@/lib/users'

const CLIENT_ROLES = ['org_admin', 'owner', 'manager', 'user'] as const

export function StatusBadge({ row }: { row: Pick<UserRow, 'isActive' | 'status'> }) {
  const t = useTranslations('app.common')
  if (row.status === 'invited') return <Badge variant="outline">{t('invited')}</Badge>
  return row.isActive ? (
    <Badge variant="secondary" className="bg-success/12 text-success">
      {t('active')}
    </Badge>
  ) : (
    <Badge variant="secondary">{t('inactive')}</Badge>
  )
}

/** Users as rows: who they are, what they may do and whether they are in. Across organizations
 * (`showOrg`) each names its organization too. */
export function UsersTable({
  rows,
  loading,
  error,
  showOrg,
  linkOrg,
  empty,
  waiting,
  actions,
}: {
  rows: UserRow[] | undefined
  loading: boolean
  error: boolean
  showOrg: boolean
  /** The reader may open organizations, so the name leads to that one's users. */
  linkOrg?: boolean
  empty: ReactNode
  /** Users with a change waiting for Super Admin approval. */
  waiting?: ReadonlySet<string>
  actions: (row: UserRow) => ReactNode
}) {
  const t = useTranslations('app')
  const columns = showOrg ? 5 : 4
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table className={showOrg ? 'min-w-[52rem]' : 'min-w-[36rem]'}>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('users.columns.name')}</TableHead>
            {showOrg && <TableHead>{t('users.columns.organization')}</TableHead>}
            <TableHead>{t('users.columns.role')}</TableHead>
            <TableHead>{t('users.columns.status')}</TableHead>
            <TableHead className="w-12">
              <span className="sr-only">{t('common.actions')}</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {loading ? (
            <TableSkeleton columns={columns} />
          ) : error ? (
            <TableMessage columns={columns}>{t('common.loadFailed')}</TableMessage>
          ) : !rows?.length ? (
            <TableMessage columns={columns}>{empty}</TableMessage>
          ) : (
            rows.map((row) => (
              <TableRow key={row.id}>
                <TableCell className="max-w-80 whitespace-normal">
                  <span className="flex items-center gap-2.5">
                    <PersonAvatar name={row.name} />
                    <span className="min-w-0 [overflow-wrap:anywhere]">
                      <span className="block font-medium">{row.name}</span>
                      <span className="block text-xs text-muted-foreground">
                        <Breakable text={row.email} />
                      </span>
                    </span>
                  </span>
                </TableCell>
                {showOrg && (
                  <TableCell className="max-w-72 whitespace-normal">
                    {linkOrg && row.orgId ? (
                      <Link
                        to="/admin/organization/$orgId/users"
                        params={{ orgId: row.orgId }}
                        className="rounded-sm outline-none hover:text-primary hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                      >
                        {row.companyName}
                      </Link>
                    ) : (
                      row.companyName
                    )}
                    <span className="block text-xs text-muted-foreground">{row.orgCode}</span>
                  </TableCell>
                )}
                <TableCell>{t(`roles.${row.role}` as 'roles.user')}</TableCell>
                <TableCell>
                  <span className="flex flex-wrap items-center gap-1">
                    <StatusBadge row={row} />
                    {waiting?.has(row.id) && <WaitingBadge />}
                  </span>
                </TableCell>
                <TableCell className="text-right">{actions(row)}</TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}

/** Edit, resend invite (invited accounts only) and delete for one user row, each for staff who
 * hold its grant. */
export function UserActions({
  row,
  canEdit,
  canDelete,
}: {
  row: UserRow
  canEdit: boolean
  canDelete: boolean
}) {
  const t = useTranslations('app')
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const resend = useAccountsResendInvite()
  const remove = useUsersDelete()
  const refresh = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  if (!canEdit && !canDelete) return null

  const resendInvite = async () => {
    try {
      await resend.mutateAsync({ data: { id: row.id } })
      toast.success(t('users.inviteSent'))
    } catch (error) {
      toast.error(errorMessage(error, t('common.somethingWrong')))
    }
  }

  const confirmDelete = async () => {
    try {
      const saved = await remove.mutateAsync({ data: { id: row.id } })
      toast.success(savedText(saved, t('users.deleted')))
      await Promise.all([refresh(), refreshApprovals()])
      return true
    } catch (error) {
      toast.error(errorMessage(error, t('common.somethingWrong')))
      return false
    }
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button variant="ghost" size="icon-sm" />}
          aria-label={`${t('common.actions')}: ${row.name}`}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-44">
          {canEdit && (
            <DropdownMenuItem onClick={() => setEditing(true)}>
              <Pencil />
              {t('common.edit')}
            </DropdownMenuItem>
          )}
          {canEdit && row.status === 'invited' && (
            <DropdownMenuItem onClick={() => void resendInvite()}>
              <MailPlus />
              {t('users.resendInvite')}
            </DropdownMenuItem>
          )}
          {canDelete && (
            <DropdownMenuItem variant="destructive" onClick={() => setDeleting(true)}>
              <Trash2 />
              {t('common.delete')}
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      <EditUserDialog user={editing ? row : null} onClose={() => setEditing(false)} />
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={t('users.deleteTitle')}
        body={t('users.deleteBody', { name: row.name, org: row.companyName })}
        confirmLabel={t('common.delete')}
        hold
        onConfirm={confirmDelete}
      />
    </>
  )
}

function useRoleOptions(): Option[] {
  const t = useTranslations('app.roles')
  return CLIENT_ROLES.map((role) => ({ value: role, label: t(role) }))
}

function EditUserDialog({ user, onClose }: { user: UserRow | null; onClose: () => void }) {
  const t = useTranslations('app')
  const update = useUsersUpdate()
  const refresh = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  const roleOptions = useRoleOptions()
  const form = useForm<{ role: string; isActive: boolean }>({
    values: { role: user?.role ?? 'user', isActive: user?.isActive ?? true },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async (values) => {
    if (!user) return
    try {
      const saved = await update.mutateAsync({ data: { id: user.id, ...values } })
      toast.success(savedText(saved, t('users.updated')))
      await Promise.all([refresh(), refreshApprovals()])
      onClose()
    } catch (error) {
      if (!showFieldErrors(error, form.setError, ['role', 'isActive'])) {
        toast.error(errorMessage(error, t('common.somethingWrong')))
      }
    }
  })

  return (
    <Dialog open={user !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t('users.editTitle')}</DialogTitle>
        </DialogHeader>
        <form id="edit-user" className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
          <div className="grid gap-0.5 text-sm">
            <span className="font-medium">{user?.name}</span>
            <span className="text-muted-foreground">
              <Breakable text={user?.email ?? ''} />
            </span>
          </div>
          <Field data-invalid={!!errors.role}>
            <FieldLabel htmlFor="edit-role">{t('users.fields.role')}</FieldLabel>
            <Controller
              control={form.control}
              name="role"
              render={({ field }) => (
                <SimpleSelect
                  id="edit-role"
                  value={field.value}
                  onChange={field.onChange}
                  options={roleOptions}
                  invalid={!!errors.role}
                />
              )}
            />
            <FieldError errors={[errors.role]} />
          </Field>
          <Controller
            control={form.control}
            name="isActive"
            render={({ field }) => (
              <label className="flex w-fit cursor-pointer items-center gap-3 text-sm">
                <Switch checked={field.value} onCheckedChange={field.onChange} />
                {t('users.fields.active')}
              </label>
            )}
          />
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button type="submit" form="edit-user" pending={isSubmitting}>
            {isSubmitting ? t('common.saving') : t('common.save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

const FIELDS = ['orgId', 'name', 'email', 'mobile', 'designation', 'role'] as const

/** Creates an invited user (ADR 0010): no password is set or mailed. `orgs` lists the
 * organizations to pick from (staff); an org admin passes their own org as `orgId`. */
export function CreateUserDialog({
  open,
  onOpenChange,
  orgId,
  orgs,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  orgId?: string
  orgs?: Option[]
}) {
  const t = useTranslations('app')
  const create = useUsersCreate()
  const refresh = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  const roleOptions = useRoleOptions()
  const schema = z.object({
    orgId: z.string().min(1, t('users.validation.organization')),
    name: z.string(),
    email: z.string(),
    mobile: z.string(),
    designation: z.string(),
    role: z.string(),
  })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: {
      orgId: orgId ?? '',
      name: '',
      email: '',
      mobile: '',
      designation: '',
      role: 'user',
    },
  })
  const { errors, isSubmitting } = form.formState

  const close = (next: boolean) => {
    if (!next) form.reset()
    onOpenChange(next)
  }

  const submit = form.handleSubmit(async (values) => {
    try {
      // Admin and Admin User changes wait for a Super Admin (202).
      const saved = await create.mutateAsync({ data: values })
      if (mailFailed(saved)) toast.warning(t('users.createdMailFailed'))
      else toast.success(savedText(saved, t('users.created')))
      await Promise.all([refresh(), refreshApprovals()])
      close(false)
    } catch (error) {
      if (!showFieldErrors(error, form.setError, FIELDS)) {
        toast.error(errorMessage(error, t('common.somethingWrong')))
      }
    }
  })

  const text = (name: 'name' | 'email' | 'mobile' | 'designation', type = 'text') => (
    <Field data-invalid={!!errors[name]}>
      <FieldLabel htmlFor={`new-user-${name}`}>{t(`users.fields.${name}`)}</FieldLabel>
      <Input
        id={`new-user-${name}`}
        type={type}
        aria-invalid={!!errors[name]}
        {...form.register(name)}
      />
      <FieldError errors={[errors[name]]} />
    </Field>
  )

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t('users.createTitle')}</DialogTitle>
        </DialogHeader>
        <form
          id="create-user"
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(e) => void submit(e)}
          noValidate
        >
          {orgs && (
            <Field data-invalid={!!errors.orgId} className="sm:col-span-2">
              <FieldLabel htmlFor="new-user-org">{t('users.fields.organization')}</FieldLabel>
              <Controller
                control={form.control}
                name="orgId"
                render={({ field }) => (
                  <SearchSelect
                    id="new-user-org"
                    value={field.value}
                    onChange={field.onChange}
                    options={orgs}
                    emptyText={t('common.noRecord')}
                    invalid={!!errors.orgId}
                  />
                )}
              />
              <FieldError errors={[errors.orgId]} />
            </Field>
          )}
          {text('name')}
          {text('email', 'email')}
          {text('mobile', 'tel')}
          {text('designation')}
          <Field data-invalid={!!errors.role}>
            <FieldLabel htmlFor="new-user-role">{t('users.fields.role')}</FieldLabel>
            <Controller
              control={form.control}
              name="role"
              render={({ field }) => (
                <SimpleSelect
                  id="new-user-role"
                  value={field.value}
                  onChange={field.onChange}
                  options={roleOptions}
                  invalid={!!errors.role}
                />
              )}
            />
            <FieldError errors={[errors.role]} />
          </Field>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => close(false)}>
            {t('common.cancel')}
          </Button>
          <Button type="submit" form="create-user" pending={isSubmitting}>
            {isSubmitting ? t('common.saving') : t('users.create')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
