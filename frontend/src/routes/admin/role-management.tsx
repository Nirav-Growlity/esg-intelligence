import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { KeyRound, MoreHorizontal, Pencil, Plus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import {
  getAccountsPlatformUsersQueryKey,
  useAccountsPlatformUsers,
  useAccountsStaffSearch,
} from '@/api/generated/accounts/accounts'
import type { PlatformUserRow, StaffCandidate } from '@/api/generated/model'
import {
  useRolesAddStaff,
  useRolesCreateUser,
  useRolesRemove,
  useRolesRename,
  useRolesSetPermissions,
} from '@/api/generated/roles/roles'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PageHeader } from '@/components/page-header'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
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
import { Sheet, SheetContent, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { StatusBadge } from '@/components/users'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { mailFailed } from '@/lib/mail'
import { pulse } from '@/lib/motion'
import { requireGrant, useSession } from '@/lib/session'
import { useDebounced } from '@/lib/use-debounced'

// Grouped by the area of the admin panel each permission opens (permissions.md).
const GROUPS = [
  { key: 'general', permissions: ['dashboard.view'] },
  {
    key: 'organizations',
    permissions: [
      'organizations.view',
      'organizations.create',
      'organizations.update',
      'organizations.delete',
      'organizations.context_switch',
    ],
  },
  { key: 'users', permissions: ['users.view', 'users.create', 'users.update', 'users.delete'] },
  {
    key: 'content',
    permissions: [
      'attachments.view',
      'resources.view',
      'materiality_assessment.view',
      'materiality_assessment.manage',
      'supplier_assessment.view',
      'supplier_assessment.manage',
      'emission_factors.view',
      'emission_factors.manage',
      'emission_factors.approve',
      'question_builder.view',
    ],
  },
  { key: 'logs', permissions: ['audit_logs.view', 'admin_logs.view'] },
  {
    key: 'platform',
    permissions: [
      'ai_settings.view',
      'duckdb_analytics.view',
      'role_management.view',
      'role_management.manage',
    ],
  },
] as const
const ALL_KEYS: string[] = GROUPS.flatMap((g) => [...g.permissions])
// What a new Admin User starts with (accounts/staff.py, DEFAULT_GRANTS).
const ADMIN_USER_DEFAULTS = [
  'dashboard.view',
  'organizations.view',
  'organizations.update',
  'organizations.context_switch',
  'users.view',
]

export const Route = createFileRoute('/admin/role-management')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'role_management.view'),
  component: RoleManagementPage,
})

function useRefresh() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: getAccountsPlatformUsersQueryKey() })
}

function RoleManagementPage() {
  const t = useTranslations('admin.roleManagement')
  const tc = useTranslations('app.common')
  const tr = useTranslations('app.roles')
  const staff = useSession().staff
  const isSuperAdmin = staff?.role === 'super_admin'
  const canManage = staff?.grants.includes('role_management.manage') ?? false
  const users = useAccountsPlatformUsers()
  const [adding, setAdding] = useState(false)
  const [accessFor, setAccessFor] = useState<PlatformUserRow | null>(null)

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          <>
            {(isSuperAdmin || staff?.grants.includes('admin_logs.view')) && (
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
      <div className="overflow-x-auto rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.name')}</TableHead>
              <TableHead>{t('columns.email')}</TableHead>
              <TableHead>{t('columns.role')}</TableHead>
              <TableHead>{t('columns.access')}</TableHead>
              <TableHead className="w-28">
                <span className="sr-only">{tc('actions')}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {users.isPending ? (
              <TableSkeleton columns={5} />
            ) : users.isError ? (
              <TableMessage columns={5}>{errorMessage(users.error, tc('loadFailed'))}</TableMessage>
            ) : !users.data.length ? (
              <TableMessage columns={5}>{t('empty')}</TableMessage>
            ) : (
              users.data.map((user) => (
                <TableRow key={user.id}>
                  <TableCell className="font-medium">
                    <span className="flex items-center gap-2">
                      {user.name}
                      {user.status === 'invited' && <StatusBadge row={user} />}
                    </span>
                  </TableCell>
                  <TableCell className="text-muted-foreground">{user.email}</TableCell>
                  <TableCell>{tr(user.role as 'admin')}</TableCell>
                  <TableCell className="tabular-nums">
                    <Badge variant="secondary">
                      {user.permissions.length === ALL_KEYS.length
                        ? t('allAccess')
                        : t('nOf', { count: user.permissions.length, total: ALL_KEYS.length })}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <RowActions
                      user={user}
                      canManage={canManage}
                      canEditAccess={isSuperAdmin && user.role !== 'super_admin'}
                      onEditAccess={() => setAccessFor(user)}
                    />
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      {canManage && (
        <AddUserDialog open={adding} onOpenChange={setAdding} withAccess={isSuperAdmin} />
      )}
      <PermissionsDrawer user={accessFor} onClose={() => setAccessFor(null)} />
    </>
  )
}

function RowActions({
  user,
  canManage,
  canEditAccess,
  onEditAccess,
}: {
  user: PlatformUserRow
  canManage: boolean
  canEditAccess: boolean
  onEditAccess: () => void
}) {
  const t = useTranslations('admin.roleManagement')
  const tc = useTranslations('app.common')
  const refresh = useRefresh()
  const remove = useRolesRemove()
  const [renaming, setRenaming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const editable = canManage && user.role === 'admin_user'
  if (!editable && !canEditAccess) {
    return <span className="text-sm text-muted-foreground">{t('readOnly')}</span>
  }
  // A person with their own org account keeps it; only the admin access goes.
  const keepsAccount = user.orgId !== null

  const confirmDelete = async () => {
    try {
      const { result } = await remove.mutateAsync({ data: { userId: user.id } })
      toast.success(result.outcome === 'deleted' ? t('removed') : t('accessRemoved'))
      await refresh()
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button variant="ghost" size="icon-sm" />}
          aria-label={`${tc('actions')}: ${user.name}`}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-44">
          {canEditAccess && (
            <DropdownMenuItem onClick={onEditAccess}>
              <KeyRound />
              {t('editAccess')}
            </DropdownMenuItem>
          )}
          {editable && (
            <>
              <DropdownMenuItem onClick={() => setRenaming(true)}>
                <Pencil />
                {t('rename')}
              </DropdownMenuItem>
              <DropdownMenuItem variant="destructive" onClick={() => setDeleting(true)}>
                <Trash2 />
                {keepsAccount ? t('removeAccess') : t('deleteUser')}
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      <RenameDialog user={renaming ? user : null} onClose={() => setRenaming(false)} />
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={keepsAccount ? t('removeAccess') : t('deleteUser')}
        body={
          keepsAccount
            ? t('removeAccessBody', { name: user.name })
            : t('deleteUserBody', { name: user.name })
        }
        confirmLabel={keepsAccount ? t('removeAccess') : t('deleteUser')}
        hold
        onConfirm={confirmDelete}
      />
    </>
  )
}

function RenameDialog({ user, onClose }: { user: PlatformUserRow | null; onClose: () => void }) {
  const t = useTranslations('admin.roleManagement')
  const tc = useTranslations('app.common')
  const refresh = useRefresh()
  const rename = useRolesRename()
  const form = useForm<{ name: string }>({ values: { name: user?.name ?? '' } })
  const { errors, isSubmitting } = form.formState

  const submit = form.handleSubmit(async ({ name }) => {
    if (!user) return
    try {
      await rename.mutateAsync({ data: { userId: user.id, name } })
      toast.success(t('renamed'))
      await refresh()
      onClose()
    } catch (error) {
      if (!showFieldErrors(error, form.setError, ['name'])) {
        toast.error(errorMessage(error, tc('somethingWrong')))
      }
    }
  })

  return (
    <Dialog open={user !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t('renameTitle')}</DialogTitle>
        </DialogHeader>
        <form id="rename-user" onSubmit={(e) => void submit(e)} noValidate>
          <Field data-invalid={!!errors.name}>
            <FieldLabel htmlFor="rename-name">{t('columns.name')}</FieldLabel>
            <Input id="rename-name" aria-invalid={!!errors.name} {...form.register('name')} />
            <FieldError errors={[errors.name]} />
          </Field>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {tc('cancel')}
          </Button>
          <Button type="submit" form="rename-user" pending={isSubmitting}>
            {isSubmitting ? tc('saving') : tc('save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function AddUserDialog({
  open,
  onOpenChange,
  withAccess,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  withAccess: boolean
}) {
  const t = useTranslations('admin.roleManagement')
  const tc = useTranslations('app.common')
  const tv = useTranslations('auth.validation')
  const tn = useTranslations('app.profile.validation')
  const refresh = useRefresh()
  const createUser = useRolesCreateUser()
  const addStaff = useRolesAddStaff()
  const [mode, setMode] = useState<'new' | 'staff'>('new')
  const [permissions, setPermissions] = useState<string[]>(ADMIN_USER_DEFAULTS)
  const [picked, setPicked] = useState<StaffCandidate | null>(null)
  const [query, setQuery] = useState('')
  const settled = useDebounced(query)
  const candidates = useAccountsStaffSearch(
    { q: settled },
    { query: { enabled: open && mode === 'staff' } },
  )
  const schema = z.object({
    name: z.string().trim().min(1, tn('nameRequired')),
    email: z
      .string()
      .trim()
      .min(1, tv('emailRequired'))
      .pipe(z.email(tv('emailInvalid'))),
  })
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: '', email: '' },
  })
  const { errors, isSubmitting } = form.formState
  const [saving, setSaving] = useState(false)

  const change = (next: boolean) => {
    if (!next) {
      form.reset()
      setMode('new')
      setPicked(null)
      setQuery('')
      setPermissions(ADMIN_USER_DEFAULTS)
    }
    onOpenChange(next)
  }

  const access = withAccess ? { permissions } : {}
  const done = async (saved: unknown, failed: string) => {
    if (mailFailed(saved)) toast.warning(failed)
    else toast.success(t('added'))
    await refresh()
    change(false)
  }

  const submitNew = form.handleSubmit(async (values) => {
    try {
      const saved = await createUser.mutateAsync({
        data: { ...values, roleKey: 'admin_user', ...access },
      })
      await done(saved, t('addedMailFailed'))
    } catch (error) {
      if (!showFieldErrors(error, form.setError, ['name', 'email'])) {
        toast.error(errorMessage(error, tc('somethingWrong')))
      }
    }
  })

  const submitStaff = async () => {
    if (!picked) return
    setSaving(true)
    try {
      const saved = await addStaff.mutateAsync({
        data: { userId: picked.id, roleKey: 'admin_user', ...access },
      })
      await done(saved, t('accessMailFailed'))
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={change}>
      <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t('addTitle')}</DialogTitle>
        </DialogHeader>
        <Tabs value={mode} onValueChange={(value) => setMode(value as 'new' | 'staff')}>
          <TabsList className="w-full">
            <TabsTrigger value="new">{t('newUser')}</TabsTrigger>
            <TabsTrigger value="staff">{t('fromStaff')}</TabsTrigger>
          </TabsList>
        </Tabs>
        {mode === 'new' ? (
          <form
            id="add-user"
            className="grid gap-4 sm:grid-cols-2"
            onSubmit={(e) => void submitNew(e)}
            noValidate
          >
            <Field data-invalid={!!errors.name}>
              <FieldLabel htmlFor="add-name">{t('columns.name')}</FieldLabel>
              <Input id="add-name" aria-invalid={!!errors.name} {...form.register('name')} />
              <FieldError errors={[errors.name]} />
            </Field>
            <Field data-invalid={!!errors.email}>
              <FieldLabel htmlFor="add-email">{t('columns.email')}</FieldLabel>
              <Input
                id="add-email"
                type="email"
                aria-invalid={!!errors.email}
                {...form.register('email')}
              />
              <FieldError errors={[errors.email]} />
            </Field>
          </form>
        ) : (
          <div className="grid gap-2">
            <Input
              type="search"
              aria-label={t('staffSearch')}
              placeholder={t('staffSearch')}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className="max-h-48 overflow-y-auto rounded-lg border">
              {candidates.data?.length ? (
                <ToggleGroup
                  aria-label={t('fromStaff')}
                  orientation="vertical"
                  spacing={0}
                  value={picked ? [picked.id] : []}
                  onValueChange={(next) => {
                    const chosen = candidates.data.find((c) => c.id === next[0])
                    if (chosen) setPicked(chosen)
                  }}
                  className="w-full rounded-none"
                >
                  {candidates.data.map((c) => (
                    <ToggleGroupItem
                      key={c.id}
                      value={c.id}
                      className="h-auto w-full flex-col items-start rounded-none! px-3 py-2 text-left font-normal aria-pressed:bg-accent aria-pressed:text-accent-foreground"
                    >
                      <span className="font-medium">{c.name}</span>
                      <span className="text-xs text-muted-foreground">{c.email}</span>
                    </ToggleGroupItem>
                  ))}
                </ToggleGroup>
              ) : (
                <p className="px-3 py-6 text-center text-sm text-muted-foreground">
                  {candidates.isPending ? '' : t('noStaff')}
                </p>
              )}
            </div>
          </div>
        )}
        {withAccess && <PermissionChecklist value={permissions} onChange={setPermissions} />}
        <DialogFooter>
          <Button variant="outline" onClick={() => change(false)}>
            {tc('cancel')}
          </Button>
          {mode === 'new' ? (
            <Button type="submit" form="add-user" pending={isSubmitting}>
              {isSubmitting ? tc('saving') : t('addUser')}
            </Button>
          ) : (
            <Button disabled={!picked} pending={saving} onClick={() => void submitStaff()}>
              {saving ? tc('saving') : t('addUser')}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function PermissionChecklist({
  value,
  onChange,
}: {
  value: string[]
  onChange: (permissions: string[]) => void
}) {
  const t = useTranslations('admin.roleManagement')
  return (
    <div className="grid gap-4">
      {GROUPS.map((group) => {
        const keys: string[] = [...group.permissions]
        const checked = keys.filter((key) => value.includes(key)).length
        const all = checked === keys.length
        return (
          <fieldset key={group.key} className="grid gap-1.5">
            <legend className="mb-1.5 flex w-full items-center justify-between text-sm font-medium">
              <span>
                {t(`groups.${group.key}`)}
                <span className="ml-2 font-normal text-muted-foreground tabular-nums">
                  {checked} / {keys.length}
                </span>
              </span>
              {keys.length > 1 && (
                <Button
                  variant="link"
                  size="xs"
                  className="h-auto px-0"
                  onClick={() =>
                    onChange(
                      all
                        ? value.filter((key) => !keys.includes(key))
                        : [...new Set([...value, ...keys])],
                    )
                  }
                >
                  {all ? t('clear') : t('selectAll')}
                </Button>
              )}
            </legend>
            {keys.map((key) => (
              <label key={key} className="flex w-fit cursor-pointer items-center gap-2 text-sm">
                <Checkbox
                  checked={value.includes(key)}
                  onCheckedChange={(on) =>
                    onChange(on ? [...value, key] : value.filter((item) => item !== key))
                  }
                />
                {t(`permissions.${key.replace('.', '__')}` as 'permissions.users__view')}
              </label>
            ))}
          </fieldset>
        )
      })}
    </div>
  )
}

function PermissionsDrawer({
  user,
  onClose,
}: {
  user: PlatformUserRow | null
  onClose: () => void
}) {
  const t = useTranslations('admin.roleManagement')
  const tc = useTranslations('app.common')
  const tr = useTranslations('app.roles')
  const refresh = useRefresh()
  const setAccess = useRolesSetPermissions()
  const saveButton = useRef<HTMLButtonElement>(null)
  const [permissions, setPermissions] = useState<string[]>([])
  const [shownUser, setShownUser] = useState(user)
  if (user !== shownUser) {
    setShownUser(user)
    if (user) setPermissions(user.permissions)
  }
  const unchanged =
    !!user &&
    permissions.length === user.permissions.length &&
    permissions.every((key) => user.permissions.includes(key))

  const save = async () => {
    if (!user) return
    try {
      await setAccess.mutateAsync({ data: { userId: user.id, permissions } })
      toast.success(t('accessUpdated'))
      pulse(saveButton.current)
      await refresh()
      onClose()
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    }
  }

  return (
    <Sheet open={user !== null} onOpenChange={(open) => !open && !setAccess.isPending && onClose()}>
      <SheetContent className="w-full gap-0 sm:max-w-md">
        <SheetHeader className="border-b">
          <SheetTitle>{t('accessFor', { name: user?.name ?? '' })}</SheetTitle>
          <p className="text-sm text-muted-foreground">{user && tr(user.role as 'admin')}</p>
        </SheetHeader>
        <div className="flex-1 overflow-y-auto p-4">
          <PermissionChecklist value={permissions} onChange={setPermissions} />
        </div>
        <SheetFooter className="flex-row items-center border-t">
          <span className="mr-auto text-sm text-muted-foreground tabular-nums">
            {t('selected', { count: permissions.length, total: ALL_KEYS.length })}
          </span>
          <Button variant="outline" onClick={onClose} disabled={setAccess.isPending}>
            {tc('cancel')}
          </Button>
          <Button
            ref={saveButton}
            onClick={() => void save()}
            disabled={unchanged}
            pending={setAccess.isPending}
          >
            {setAccess.isPending ? tc('saving') : tc('save')}
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}
