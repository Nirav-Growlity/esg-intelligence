import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { z } from 'zod'

import { useAccountsStaffSearch } from '@/api/generated/accounts/accounts'
import type { StaffCandidate } from '@/api/generated/model'
import { useRolesAddStaff, useRolesCreateUser } from '@/api/generated/roles/roles'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { ADMIN_USER_DEFAULTS } from '@/lib/admin/permissions'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { mailFailed } from '@/lib/mail'
import { useDebounced } from '@/lib/use-debounced'

import { PermissionChecklist } from './permission-checklist'
import { useRefreshStaff } from './use-refresh-staff'

/** A new Admin User, or Growlity staff who get into the admin panel. */
export function AddUserDialog({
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
  const refresh = useRefreshStaff()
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
        {withAccess && (
          <PermissionChecklist
            value={permissions}
            onSet={(keys, on) =>
              setPermissions((now) => {
                const rest = now.filter((key) => !keys.includes(key))
                return on ? [...rest, ...keys] : rest
              })
            }
          />
        )}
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
