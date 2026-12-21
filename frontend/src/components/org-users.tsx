import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import type { OrgUserRow } from '@/api/generated/model'
import {
  useOrgUsersCreate,
  useOrgUsersDelete,
  useOrgUsersUpdate,
} from '@/api/generated/org-users/org-users'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { MultiSearchSelect } from '@/components/search-select'
import { type Option, SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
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
import { StatusBadge } from '@/components/users'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { mailFailed } from '@/lib/mail'
import { useRefreshUsers } from '@/lib/users'

// An org admin adds Managers and Owners only (permissions.md, "Org users insert").
const ORG_USER_ROLES = ['manager', 'owner'] as const

/** "All Sites" for an org admin, the names otherwise, or "No sites assigned". */
function AssignedSites({ row }: { row: OrgUserRow }) {
  const t = useTranslations('app.users')
  if (row.role === 'org_admin') return <span>{t('allSites')}</span>
  if (!row.sites.length)
    return <span className="text-muted-foreground">{t('noSitesAssigned')}</span>
  return <span className="line-clamp-2 max-w-64">{row.sites.map((s) => s.name).join(', ')}</span>
}

export function OrgUsersTable({
  rows,
  loading,
  error,
  sites,
  canManage,
}: {
  rows: OrgUserRow[] | undefined
  loading: boolean
  error: boolean
  sites: Option[]
  canManage: boolean
}) {
  const t = useTranslations('app')
  const columns = 6
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('users.columns.name')}</TableHead>
            <TableHead>{t('users.columns.email')}</TableHead>
            <TableHead>{t('users.columns.role')}</TableHead>
            <TableHead>{t('users.columns.assignedSites')}</TableHead>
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
            <TableMessage columns={columns}>{t('users.empty')}</TableMessage>
          ) : (
            rows.map((row) => (
              <TableRow key={row.id}>
                <TableCell className="font-medium">{row.name}</TableCell>
                <TableCell className="text-muted-foreground">{row.email}</TableCell>
                <TableCell>{t(`roles.${row.role}` as 'roles.user')}</TableCell>
                <TableCell>
                  <AssignedSites row={row} />
                </TableCell>
                <TableCell>
                  <StatusBadge row={row} />
                </TableCell>
                <TableCell className="text-right">
                  {/* An org admin's own row is view only (permissions.md, org users table). */}
                  {canManage && row.role !== 'org_admin' && (
                    <OrgUserActions row={row} sites={sites} />
                  )}
                </TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}

function OrgUserActions({ row, sites }: { row: OrgUserRow; sites: Option[] }) {
  const t = useTranslations('app')
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const remove = useOrgUsersDelete()
  const refresh = useRefreshUsers()

  const confirmDelete = async () => {
    try {
      await remove.mutateAsync({ data: { id: row.id } })
      toast.success(t('users.deleted'))
      await refresh()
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
          aria-label={t('common.actions')}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-40">
          <DropdownMenuItem onClick={() => setEditing(true)}>
            <Pencil />
            {t('common.edit')}
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onClick={() => setDeleting(true)}>
            <Trash2 />
            {t('common.delete')}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <EditOrgUserDialog
        user={editing ? row : null}
        sites={sites}
        onClose={() => setEditing(false)}
      />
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

function SitesField({
  id,
  value,
  onChange,
  error,
  sites,
}: {
  id: string
  value: string[]
  onChange: (value: string[]) => void
  error: { message?: string } | undefined
  sites: Option[]
}) {
  const t = useTranslations('app.users')
  return (
    <Field data-invalid={!!error} className="sm:col-span-2">
      <FieldLabel htmlFor={id}>{t('fields.sites')}</FieldLabel>
      <MultiSearchSelect
        id={id}
        value={value}
        onChange={onChange}
        options={sites}
        placeholder={t('selectSites')}
        emptyText={t('noMatches')}
        invalid={!!error}
      />
      <FieldError errors={[error]} />
    </Field>
  )
}

function EditOrgUserDialog({
  user,
  sites,
  onClose,
}: {
  user: OrgUserRow | null
  sites: Option[]
  onClose: () => void
}) {
  const t = useTranslations('app')
  const update = useOrgUsersUpdate()
  const refresh = useRefreshUsers()
  const form = useForm<{ isActive: boolean; siteIds: string[] }>({
    values: { isActive: user?.isActive ?? true, siteIds: user?.sites.map((site) => site.id) ?? [] },
  })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async (values) => {
    if (!user) return
    try {
      await update.mutateAsync({ data: { id: user.id, ...values } })
      toast.success(t('users.updated'))
      await refresh()
      onClose()
    } catch (error) {
      if (!showFieldErrors(error, form.setError, ['isActive', 'siteIds'])) {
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
        <form id="edit-org-user" className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
          <div className="grid gap-0.5 text-sm">
            <span className="font-medium">{user?.name}</span>
            <span className="text-muted-foreground">{user?.email}</span>
          </div>
          <Controller
            control={form.control}
            name="siteIds"
            render={({ field }) => (
              <SitesField
                id="edit-org-user-sites"
                value={field.value}
                onChange={field.onChange}
                error={errors.siteIds}
                sites={sites}
              />
            )}
          />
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
          <Button type="submit" form="edit-org-user" pending={isSubmitting}>
            {isSubmitting ? t('common.saving') : t('common.save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

const CREATE_FIELDS = ['name', 'email', 'mobile', 'designation', 'role', 'siteIds'] as const

interface CreateValues {
  name: string
  email: string
  mobile: string
  designation: string
  role: string
  siteIds: string[]
}

const NEW_USER: CreateValues = {
  name: '',
  email: '',
  mobile: '',
  designation: '',
  role: 'manager',
  siteIds: [],
}

/** An org admin invites a Manager or Owner with at least one site (ADR 0010: no password). */
export function CreateOrgUserDialog({
  open,
  onOpenChange,
  sites,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  sites: Option[]
}) {
  const t = useTranslations('app')
  const create = useOrgUsersCreate()
  const refresh = useRefreshUsers()
  const form = useForm<CreateValues>({ defaultValues: NEW_USER })
  const { errors, isSubmitting } = form.formState
  const roleOptions = ORG_USER_ROLES.map((role) => ({ value: role, label: t(`roles.${role}`) }))

  const close = (next: boolean) => {
    if (!next) form.reset()
    onOpenChange(next)
  }

  const submit = form.handleSubmit(async (values) => {
    try {
      const saved = await create.mutateAsync({ data: values })
      if (mailFailed(saved)) toast.warning(t('users.createdMailFailed'))
      else toast.success(t('users.created'))
      await refresh()
      close(false)
    } catch (error) {
      if (!showFieldErrors(error, form.setError, CREATE_FIELDS)) {
        toast.error(errorMessage(error, t('common.somethingWrong')))
      }
    }
  })

  const text = (name: 'name' | 'email' | 'mobile' | 'designation', type = 'text') => (
    <Field data-invalid={!!errors[name]}>
      <FieldLabel htmlFor={`new-org-user-${name}`}>{t(`users.fields.${name}`)}</FieldLabel>
      <Input
        id={`new-org-user-${name}`}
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
          id="create-org-user"
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(e) => void submit(e)}
          noValidate
        >
          {text('name')}
          {text('email', 'email')}
          {text('mobile', 'tel')}
          {text('designation')}
          <Field data-invalid={!!errors.role} className="sm:col-span-2">
            <FieldLabel htmlFor="new-org-user-role">{t('users.fields.role')}</FieldLabel>
            <Controller
              control={form.control}
              name="role"
              render={({ field }) => (
                <SimpleSelect
                  id="new-org-user-role"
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
            name="siteIds"
            render={({ field }) => (
              <SitesField
                id="new-org-user-sites"
                value={field.value}
                onChange={field.onChange}
                error={errors.siteIds}
                sites={sites}
              />
            )}
          />
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => close(false)}>
            {t('common.cancel')}
          </Button>
          <Button type="submit" form="create-org-user" pending={isSubmitting}>
            {isSubmitting ? t('common.saving') : t('users.create')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
