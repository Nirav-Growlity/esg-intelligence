import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import type { PlatformUserRow } from '@/api/generated/model'
import { useRolesRemove, useRolesRename } from '@/api/generated/roles/roles'
import { ConfirmDialog } from '@/components/confirm-dialog'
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
import { errorMessage, showFieldErrors } from '@/lib/errors'

import { useRefreshStaff } from './use-refresh-staff'

/** What can be done with an Admin User's account: the rest of the staff has none of it. */
export function PersonMenu({ user }: { user: PlatformUserRow }) {
  const t = useTranslations('admin.roleManagement')
  const tc = useTranslations('app.common')
  const refresh = useRefreshStaff()
  const remove = useRolesRemove()
  const [renaming, setRenaming] = useState(false)
  const [deleting, setDeleting] = useState(false)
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
          render={<Button variant="ghost" size="icon" />}
          aria-label={`${tc('actions')}: ${user.name}`}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-44">
          <DropdownMenuItem onClick={() => setRenaming(true)}>
            <Pencil />
            {t('rename')}
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onClick={() => setDeleting(true)}>
            <Trash2 />
            {keepsAccount ? t('removeAccess') : t('deleteUser')}
          </DropdownMenuItem>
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
  const refresh = useRefreshStaff()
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
