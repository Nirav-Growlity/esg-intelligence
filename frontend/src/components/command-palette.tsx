import { Autocomplete } from '@base-ui/react/autocomplete'
import { useNavigate } from '@tanstack/react-router'
import { CornerDownLeft, type LucideIcon, Search } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog'
import { Kbd } from '@/components/ui/kbd'

export interface PaletteLink {
  /** A page, or something that opens over the current one. */
  to?: string
  onOpen?: () => void
  label: string
  icon?: LucideIcon
}

export interface PaletteGroup {
  value: string
  items: PaletteLink[]
}

/** Ctrl/⌘K: jump to any page the sidebar or the account menu shows (ADR 0023 G4). It
 * lists nothing else. */
export function CommandPalette({
  open,
  onOpenChange,
  groups,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  groups: PaletteGroup[]
}) {
  const t = useTranslations('app.nav')
  const navigate = useNavigate()
  const go = ({ to, onOpen }: PaletteLink) => {
    onOpenChange(false)
    if (to) void navigate({ to })
    else onOpen?.()
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className="top-[18svh] max-w-[min(36rem,calc(100%-2rem))] translate-y-0 gap-0 overflow-hidden p-0 sm:max-w-[min(36rem,calc(100%-2rem))]"
      >
        <DialogTitle className="sr-only">{t('search')}</DialogTitle>
        <Autocomplete.Root
          items={groups}
          itemToStringValue={(item: PaletteLink) => item.label}
          inline
          open
          autoHighlight="always"
          keepHighlight
        >
          <div className="flex h-12 items-center gap-2.5 border-b px-4">
            <Search className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <Autocomplete.Input
              aria-label={t('search')}
              placeholder={t('search')}
              className="h-full flex-1 bg-transparent text-base outline-none placeholder:text-muted-foreground"
            />
            <Kbd>{t('escape')}</Kbd>
          </div>
          <Autocomplete.Empty className="px-4 py-8 text-center text-sm text-muted-foreground empty:p-0">
            {t('noResults')}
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
                      key={item.label}
                      value={item}
                      onClick={() => go(item)}
                      className="group/item flex h-9 cursor-default items-center gap-2.5 rounded-lg px-2.5 text-sm outline-none select-none data-highlighted:bg-accent data-highlighted:text-accent-foreground"
                    >
                      {item.icon && (
                        <item.icon
                          className="size-4 shrink-0 text-muted-foreground group-data-highlighted/item:text-accent-foreground"
                          aria-hidden
                        />
                      )}
                      <span className="truncate">{item.label}</span>
                      <CornerDownLeft
                        className="ml-auto hidden size-3.5 group-data-highlighted/item:block"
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
