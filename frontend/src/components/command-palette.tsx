import { Autocomplete } from '@base-ui/react/autocomplete'
import { useNavigate } from '@tanstack/react-router'
import { CornerDownLeft, type LucideIcon, Search } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslations } from 'use-intl'

import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog'
import { Kbd } from '@/components/ui/kbd'

export interface PaletteLink {
  /** A page, or something that opens over the current one. */
  to?: string
  onOpen?: () => void
  label: string
  icon?: LucideIcon
  /** Tells two results with the same name apart. */
  id?: string
  /** Under the label and searched with it (an organization's code, a user's email). */
  detail?: string
  /** In place of the icon (a logo, a person's initials). */
  mark?: ReactNode
}

export interface PaletteGroup {
  value: string
  items: PaletteLink[]
}

/** What the admin panel adds: its organizations and users (ADR 0039). */
export interface PaletteExtras {
  groups: PaletteGroup[]
  /** Names what can be found, in the empty box. */
  placeholder: string
  /** The text typed so far, for results that come from the server. */
  onQuery: (query: string) => void
  /** Results are on their way, so nothing found yet means nothing. */
  searching: boolean
}

/** Ctrl/⌘K: jump to any page the sidebar or the account menu shows (ADR 0023 G4), and in the
 * admin panel to any organization or user (ADR 0039). */
export function CommandPalette({
  open,
  onOpenChange,
  groups,
  extras,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  groups: PaletteGroup[]
  extras?: PaletteExtras
}) {
  const t = useTranslations('app.nav')
  const navigate = useNavigate()
  const go = ({ to, onOpen }: PaletteLink) => {
    onOpenChange(false)
    if (to) void navigate({ to })
    else onOpen?.()
  }
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      onOpenChangeComplete={(now) => !now && extras?.onQuery('')}
    >
      <DialogContent
        showCloseButton={false}
        className="top-[18svh] max-w-[min(36rem,calc(100%-2rem))] translate-y-0 gap-0 overflow-hidden p-0 sm:max-w-[min(36rem,calc(100%-2rem))]"
      >
        <DialogTitle className="sr-only">{t('search')}</DialogTitle>
        <Autocomplete.Root
          items={groups}
          itemToStringValue={({ label, detail }: PaletteLink) =>
            detail ? `${label} ${detail}` : label
          }
          onValueChange={extras?.onQuery}
          inline
          open
          autoHighlight="always"
          keepHighlight
        >
          <div className="flex h-12 items-center gap-2.5 border-b px-4">
            <Search className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <Autocomplete.Input
              aria-label={t('search')}
              placeholder={extras?.placeholder ?? t('search')}
              className="h-full flex-1 bg-transparent text-base outline-none placeholder:text-muted-foreground"
            />
            <Kbd>{t('escape')}</Kbd>
          </div>
          <Autocomplete.Empty className="px-4 py-8 text-center text-sm text-muted-foreground empty:p-0">
            {!extras?.searching && t('noResults')}
          </Autocomplete.Empty>
          <Autocomplete.List className="max-h-[min(24rem,50svh)] overflow-y-auto overscroll-contain p-1.5 empty:p-0">
            {(group: PaletteGroup) => (
              <Autocomplete.Group key={group.value} items={group.items} className="pb-1">
                <Autocomplete.GroupLabel className="px-2.5 pt-2 pb-1 text-xs font-medium text-muted-foreground">
                  {group.value}
                </Autocomplete.GroupLabel>
                <Autocomplete.Collection>
                  {(item: PaletteLink) => (
                    <Autocomplete.Item
                      key={item.id ?? item.label}
                      value={item}
                      onClick={() => go(item)}
                      className="group/item flex min-h-9 cursor-default items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm outline-none select-none data-highlighted:bg-accent data-highlighted:text-accent-foreground"
                    >
                      {item.mark}
                      {item.icon && (
                        <item.icon
                          className="size-4 shrink-0 text-muted-foreground group-data-highlighted/item:text-accent-foreground"
                          aria-hidden
                        />
                      )}
                      {item.detail ? (
                        <span className="min-w-0 [overflow-wrap:anywhere]">
                          {item.label}{' '}
                          <span className="block text-xs text-muted-foreground group-data-highlighted/item:text-accent-foreground">
                            {item.detail}
                          </span>
                        </span>
                      ) : (
                        <span className="truncate">{item.label}</span>
                      )}
                      <CornerDownLeft
                        className="ml-auto hidden size-3.5 shrink-0 group-data-highlighted/item:block"
                        aria-hidden
                      />
                    </Autocomplete.Item>
                  )}
                </Autocomplete.Collection>
              </Autocomplete.Group>
            )}
          </Autocomplete.List>
        </Autocomplete.Root>
      </DialogContent>
    </Dialog>
  )
}
