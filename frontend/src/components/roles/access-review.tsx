import { Undo2 } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { PERMISSION_GROUPS, permissionKey } from '@/lib/admin/permissions'

import type { AccessDraft } from './use-access-draft'

/** Every unsaved change to access, person by person, each one undone on its own. */
export function AccessReview({
  open,
  onOpenChange,
  draft,
  action,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  draft: AccessDraft
  action: ReactNode
}) {
  const t = useTranslations('admin.roleManagement')
  const tn = useTranslations('admin.customer.save')
  const tc = useTranslations('app.common')
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t('reviewTitle')}</DialogTitle>
        </DialogHeader>
        <div className="-mx-4 grid max-h-[60svh] gap-5 overflow-y-auto px-4">
          {draft.changes.map(({ person, granted }) => (
            <section key={person.id} aria-label={person.name} className="grid gap-1">
              <h3 className="text-sm font-medium [overflow-wrap:anywhere]">{person.name}</h3>
              <ul className="divide-y rounded-lg border">
                {PERMISSION_GROUPS.flatMap((group) =>
                  group.permissions.flatMap((permission) => {
                    const change = draft.changes.find((c) => c.person.id === person.id)
                    const now = granted.includes(permission)
                    if (!now && !change?.removed.includes(permission)) return []
                    const label = t('permission', {
                      group: t(`groups.${group.key}`),
                      permission: t(permissionKey(permission)),
                    })
                    return (
                      <li
                        key={permission}
                        className="flex items-center gap-3 py-1 pr-1 pl-3 text-sm"
                      >
                        <span className="min-w-0 flex-1">{label}</span>
                        <Badge
                          variant="secondary"
                          className={
                            now
                              ? 'bg-success/12 text-success'
                              : 'bg-destructive/10 text-destructive dark:bg-destructive/20'
                          }
                        >
                          {now ? t('granted') : t('taken')}
                        </Badge>
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={tn('undo', { field: label })}
                          onClick={() => draft.set(person.id, [permission], !now)}
                        >
                          <Undo2 />
                        </Button>
                      </li>
                    )
                  }),
                )}
              </ul>
            </section>
          ))}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {tc('cancel')}
          </Button>
          {action}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
