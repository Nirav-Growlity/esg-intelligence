import { Check, Minus } from 'lucide-react'
import { type KeyboardEvent, memo, useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { PlatformUserRow } from '@/api/generated/model'
import { PersonAvatar } from '@/components/person-avatar'
import { Checkbox } from '@/components/ui/checkbox'
import {
  type AccessEdits,
  accessWith,
  PERMISSION_GROUPS,
  PERMISSION_KEYS,
  permissionKey,
} from '@/lib/admin/permissions'
import { cn } from '@/lib/utils'

import { CHECKBOX } from './checkbox-class'

const STEPS: Partial<Record<string, [row: number, column: number]>> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
}

/** Everyone side by side, one row per permission. The grid is a single tab stop; the arrow keys
 * move between its boxes. */
export function PermissionGrid({
  people,
  edits,
  canEdit,
  openId,
  panelId,
  onOpen,
  onSet,
}: {
  people: PlatformUserRow[]
  edits: AccessEdits
  canEdit: (person: PlatformUserRow) => boolean
  openId: string | undefined
  panelId: string
  onOpen: (person: PlatformUserRow) => void
  onSet: (personId: string, permissions: readonly string[], on: boolean) => void
}) {
  const t = useTranslations('admin.roleManagement')
  const tr = useTranslations('app.roles')
  const tn = useTranslations('admin.customer.save')
  const tc = useTranslations('app.common')
  const columns = people.map((person) => ({
    person,
    editable: canEdit(person),
    before: new Set(person.permissions),
    after: new Set(accessWith(person, edits)),
  }))
  const [focused, setFocused] = useState<string | null>(null)
  const openColumn = useRef<HTMLTableCellElement>(null)
  // The panel takes room from the grid, so the person it shows may have to come back into view.
  useEffect(() => {
    openColumn.current?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }, [openId])

  const boxes = columns.flatMap(({ editable }, column) => (editable ? [column] : []))
  const [focusedRow, focusedColumn] = focused?.split(':').map(Number) ?? [0, boxes[0]]
  const tabStop = boxes.includes(focusedColumn) ? `${focusedRow}:${focusedColumn}` : `0:${boxes[0]}`

  const onKeyDown = (event: KeyboardEvent<HTMLTableElement>) => {
    const step = STEPS[event.key]
    const cell = (event.target as HTMLElement).closest<HTMLElement>('[data-cell]')
    if (!step || !cell?.dataset.cell || event.ctrlKey || event.metaKey || event.altKey) return
    const [row, column] = cell.dataset.cell.split(':').map(Number)
    event.preventDefault()
    event.currentTarget
      .querySelector<HTMLElement>(
        `[data-cell="${row + step[0]}:${column + step[1]}"] [role=checkbox]`,
      )
      ?.focus()
  }

  return (
    // Focus never lands under the names or the permission column, which stay in place.
    <div
      role="region"
      aria-label={t('columns.access')}
      className={cn(
        'relative min-h-0 min-w-0 flex-1 scroll-pt-32 scroll-pl-68 overflow-auto overscroll-contain',
        openId && 'max-xl:scroll-pr-88 max-xl:pr-88',
      )}
    >
      <table className="border-separate border-spacing-0 text-sm" onKeyDown={onKeyDown}>
        <thead>
          <tr>
            <td className="sticky top-0 left-0 z-30 w-68 min-w-68 border-r border-b bg-background" />
            {columns.map(({ person, before, after }) => {
              const open = person.id === openId
              const changed = PERMISSION_KEYS.some((key) => before.has(key) !== after.has(key))
              return (
                <th
                  key={person.id}
                  ref={open ? openColumn : undefined}
                  scope="col"
                  className={cn(
                    'sticky top-0 z-20 w-28 min-w-28 border-b p-0 align-top font-normal',
                    // The open person's column carries a line as well as the tint.
                    open ? 'border-b-primary bg-accent' : 'bg-background',
                  )}
                >
                  <button
                    type="button"
                    aria-expanded={open}
                    aria-controls={open ? panelId : undefined}
                    onClick={() => onOpen(person)}
                    className="grid w-full justify-items-center gap-1 px-2 py-3 transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset aria-expanded:hover:bg-transparent"
                  >
                    <span className="relative">
                      <PersonAvatar name={person.name} size="sm" />
                      {changed && (
                        <span
                          role="img"
                          aria-label={tn('region')}
                          className="absolute -top-0.5 -right-2.5 size-2 rounded-full bg-primary"
                        />
                      )}
                    </span>
                    <span className="line-clamp-2 text-[0.8125rem] leading-4.5 font-medium [overflow-wrap:anywhere]">
                      {person.name}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {tr(person.role as 'admin')}
                      {person.status === 'invited' && (
                        <span className="block">{tc('invited')}</span>
                      )}
                    </span>
                  </button>
                </th>
              )
            })}
          </tr>
        </thead>
        {PERMISSION_GROUPS.map((group) => (
          <tbody key={group.key}>
            <tr>
              <th
                scope="rowgroup"
                className="sticky left-0 z-10 border-b bg-muted px-4 py-1.5 text-left font-medium lg:pl-8"
              >
                {t(`groups.${group.key}`)}
              </th>
              <td colSpan={columns.length} className="border-b bg-muted" />
            </tr>
            {group.permissions.map((permission) => {
              const row = PERMISSION_KEYS.indexOf(permission)
              const label = t(permissionKey(permission))
              return (
                <tr key={permission} className="group/row">
                  <th
                    scope="row"
                    className="sticky left-0 z-10 w-68 min-w-68 border-r border-b bg-background px-4 text-left font-normal group-hover/row:bg-muted lg:pl-8"
                  >
                    {label}
                  </th>
                  {columns.map(({ person, editable, before, after }, column) => (
                    <AccessCell
                      key={person.id}
                      at={`${row}:${column}`}
                      personId={person.id}
                      permission={permission}
                      label={t('cell', {
                        group: t(`groups.${group.key}`),
                        permission: label,
                        name: person.name,
                      })}
                      on={after.has(permission)}
                      changed={before.has(permission) !== after.has(permission)}
                      open={person.id === openId}
                      editable={editable}
                      tabStop={tabStop === `${row}:${column}`}
                      onFocus={setFocused}
                      onSet={onSet}
                    />
                  ))}
                </tr>
              )
            })}
          </tbody>
        ))}
      </table>
    </div>
  )
}

// Hundreds of boxes: only the one that changed draws again.
const AccessCell = memo(function AccessCell({
  at,
  personId,
  permission,
  label,
  on,
  changed,
  open,
  editable,
  tabStop,
  onFocus,
  onSet,
}: {
  at: string
  personId: string
  permission: string
  label: string
  on: boolean
  changed: boolean
  open: boolean
  editable: boolean
  tabStop: boolean
  onFocus: (at: string) => void
  onSet: (personId: string, permissions: readonly string[], on: boolean) => void
}) {
  return (
    <td
      data-cell={at}
      className={cn('border-b p-0 group-hover/row:bg-muted/60', open && 'bg-accent/60')}
    >
      {editable ? (
        <label className="grid h-9 cursor-pointer place-items-center">
          <span
            className={cn(
              'grid h-7 w-9 place-items-center rounded-md transition-colors duration-150',
              changed && 'bg-primary/20 ring-1 ring-primary/40 ring-inset',
            )}
          >
            <Checkbox
              aria-label={label}
              className={CHECKBOX}
              checked={on}
              tabIndex={tabStop ? 0 : -1}
              onFocus={() => onFocus(at)}
              onCheckedChange={(next) => onSet(personId, [permission], next)}
            />
          </span>
        </label>
      ) : (
        <span className="grid h-9 place-items-center">
          <AccessMark on={on} />
        </span>
      )}
    </td>
  )
})

/** Access that can only be read. */
export function AccessMark({ on }: { on: boolean }) {
  const t = useTranslations('admin.roleManagement')
  const Icon = on ? Check : Minus
  return (
    <>
      <Icon
        aria-hidden
        className={cn('size-4', on ? 'text-success' : 'text-muted-foreground/60')}
      />
      <span className="sr-only">{on ? t('allowed') : t('notAllowed')}</span>
    </>
  )
}
