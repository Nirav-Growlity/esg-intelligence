import { X } from 'lucide-react'
import { useTranslations } from 'use-intl'

import type { FilterOptions } from '@/api/generated/model'
import { SearchField } from '@/components/admin/search-field'
import { Button } from '@/components/ui/button'
import type { AuditSearch } from '@/lib/audit'

import { AddFilter } from './add-filter'
import type { Variant } from './api'
import type { Chip } from './chips'
import { ExportMenu } from './export-menu'
import { useFilterKinds } from './filter-options'
import { useSearchText } from './use-search-text'

/** What narrows a staff log: the search box, one menu for everything else, and what is on now.
 * Staff read across every customer, so there are too many filters to keep them all open. */
export function StaffFilters({
  variant,
  orgId,
  search,
  options,
  chips,
  onChange,
}: {
  variant: Variant
  orgId?: string
  search: AuditSearch
  options: FilterOptions | undefined
  chips: Chip[]
  onChange: (next: AuditSearch) => void
}) {
  const t = useTranslations('audit')
  const set = (patch: AuditSearch) => onChange({ ...search, ...patch, page: undefined })
  const [text, setText] = useSearchText(search.q, (q) => set({ q }))
  const kinds = useFilterKinds({ variant, orgId, search, options })
  return (
    <div className="mb-4 grid gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <SearchField
          className="sm:w-80"
          label={t('searchAuditLog')}
          placeholder={t('searchPlaceholder')}
          value={text}
          onChange={setText}
        />
        <AddFilter kinds={kinds} search={search} onFilter={set} />
        {variant !== 'admin' && (
          <div className="ml-auto">
            <ExportMenu variant={variant} search={orgId ? { ...search, orgId } : search} />
          </div>
        )}
      </div>
      {chips.length > 0 && (
        <ul className="flex flex-wrap items-center gap-1.5 text-sm">
          {chips.map(({ key, kind, value, label, remove }) => {
            const shown = value ?? label
            return (
              <li
                key={key}
                className="flex min-h-8 items-center gap-1.5 rounded-lg bg-muted pl-2.5"
              >
                {kind && <span className="text-muted-foreground">{kind}</span>}
                <span className="[overflow-wrap:anywhere]">{shown}</span>
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-8"
                  aria-label={t('removeSpecificFilter', {
                    filter: [kind, shown].filter(Boolean).join(' '),
                  })}
                  onClick={() => set(remove)}
                >
                  <X />
                </Button>
              </li>
            )
          })}
          <li>
            <Button
              variant="ghost"
              size="sm"
              className="text-accent-foreground"
              onClick={() => onChange({})}
            >
              {t('clearAll')}
            </Button>
          </li>
        </ul>
      )}
    </div>
  )
}
