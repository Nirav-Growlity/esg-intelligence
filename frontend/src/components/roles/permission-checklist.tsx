import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { PERMISSION_GROUPS, permissionKey } from '@/lib/admin/permissions'
import { cn } from '@/lib/utils'

import { CHECKBOX } from './checkbox-class'
import { AccessMark } from './permission-grid'

/** One person's permissions by area, each area switched at once if need be. Read only without
 * `onSet`; `saved` marks what differs from it. */
export function PermissionChecklist({
  value,
  saved,
  onSet,
}: {
  value: readonly string[]
  saved?: readonly string[]
  onSet?: (permissions: readonly string[], on: boolean) => void
}) {
  const t = useTranslations('admin.roleManagement')
  return (
    <div className="grid gap-5">
      {PERMISSION_GROUPS.map((group) => {
        const keys: readonly string[] = group.permissions
        const checked = keys.filter((key) => value.includes(key)).length
        const all = checked === keys.length
        return (
          <fieldset key={group.key} className="grid">
            <legend className="mb-1 flex w-full items-center justify-between text-sm font-medium">
              <span>
                {t(`groups.${group.key}`)}
                <span className="ml-2 font-normal text-muted-foreground tabular-nums">
                  {t('nOf', { count: checked, total: keys.length })}
                </span>
              </span>
              {onSet && keys.length > 1 && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="-mr-2.5 text-accent-foreground"
                  aria-label={`${all ? t('clear') : t('selectAll')}: ${t(`groups.${group.key}`)}`}
                  onClick={() => onSet(keys, !all)}
                >
                  {all ? t('clear') : t('selectAll')}
                </Button>
              )}
            </legend>
            {keys.map((key) => {
              const on = value.includes(key)
              const className =
                '-mx-2 flex min-h-8 items-center gap-2.5 rounded-md px-2 text-sm transition-colors duration-150 max-md:min-h-11'
              return onSet ? (
                <label
                  key={key}
                  className={cn(
                    className,
                    'cursor-pointer hover:bg-muted',
                    saved && saved.includes(key) !== on && 'bg-primary/15 hover:bg-primary/20',
                  )}
                >
                  <Checkbox
                    className={CHECKBOX}
                    checked={on}
                    onCheckedChange={(next) => onSet([key], next)}
                  />
                  {t(permissionKey(key))}
                </label>
              ) : (
                <p key={key} className={cn(className, !on && 'text-muted-foreground')}>
                  <AccessMark on={on} />
                  {t(permissionKey(key))}
                </p>
              )
            })}
          </fieldset>
        )
      })}
    </div>
  )
}
