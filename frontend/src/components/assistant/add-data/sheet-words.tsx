import { TriangleAlert } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { SearchSelect } from '@/components/search-select'
import { StatusBadge } from '@/components/approvals/status'
import { Alert, AlertTitle } from '@/components/ui/alert'
import { asText } from '@/lib/ghg/form-engine'
import type { Word } from '@/lib/sheets/rows'
import { cn } from '@/lib/utils'

const ROW =
  'grid grid-cols-[minmax(0,1fr)] items-center gap-x-4 gap-y-1.5 px-3 sm:grid-cols-[minmax(0,1fr)_5rem_18rem] lg:grid-cols-[minmax(0,1fr)_7rem_30rem]'

const yearsOf = (word: Word) => [...word.years].join(', ')

/** What sets a word apart from one of the same text whose list has other options. */
function apart(word: Word, group: readonly Word[]): string {
  const alike = group.filter((w) => w.text === word.text && (w.text || w.of === word.of))
  return [(w: Word) => w.of, yearsOf]
    .filter((detail) => new Set(alike.map(detail)).size > 1)
    .map((detail) => detail(word))
    .filter(Boolean)
    .join(', ')
}

/** The sheet's names that are no option of their list, and what each is entered as. A suggested
 * one says so until the person chooses it. */
export function WordList({
  words,
  chosen,
  failed,
  onChoose,
}: {
  words: readonly Word[]
  /** The keys the person settled. */
  chosen: ReadonlySet<string>
  failed: boolean
  onChoose: (key: string, value: string | null) => void
}) {
  const t = useTranslations('assistant.addData.words')
  const byField = new Map<string, Word[]>()
  for (const word of words) {
    byField.set(word.field.id, [...(byField.get(word.field.id) ?? []), word])
  }
  return (
    <>
      {failed && (
        <Alert className="text-warning">
          <TriangleAlert />
          <AlertTitle>{t('failed')}</AlertTitle>
        </Alert>
      )}
      {[...byField].map(([id, group]) => (
        <section key={id} aria-labelledby={`sheet-words-${id}`} className="grid gap-2">
          <h3 id={`sheet-words-${id}`} className="font-medium">
            {group[0].field.label || id}
          </h3>
          <div className="rounded-xl border bg-card">
            <div
              aria-hidden
              className={cn(ROW, 'hidden border-b bg-muted/50 py-2 text-muted-foreground sm:grid')}
            >
              <span>{t('inFile')}</span>
              <span />
              <span>{t('enteredAs')}</span>
            </div>
            <ul className="divide-y">
              {group.map((word, n) => (
                <li key={word.key} className={cn(ROW, 'py-2.5')}>
                  <div className="min-w-0">
                    <label
                      htmlFor={`sheet-word-${id}-${n}`}
                      className={cn(
                        '[overflow-wrap:anywhere]',
                        word.text ? 'font-medium' : 'text-muted-foreground',
                      )}
                    >
                      {word.text || (word.of ? t('nothingFor', { name: word.of }) : t('nothing'))}
                      {apart(word, group) && (
                        <span className="font-normal text-muted-foreground tabular-nums">
                          , {apart(word, group)}
                        </span>
                      )}
                    </label>
                    {word.from && (
                      <p className="text-xs text-muted-foreground">
                        {t(word.from === 'site' ? 'fromSite' : 'fromHeading')}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-muted-foreground tabular-nums">
                    {t('rows', { count: word.rows.size })}
                  </div>
                  <div className="flex items-center gap-2">
                    <SearchSelect
                      id={`sheet-word-${id}-${n}`}
                      value={word.value ?? ''}
                      invalid={word.value === null}
                      clearable
                      options={word.options.map((o) => ({
                        value: asText(o.value),
                        label: o.group ? `${o.group} - ${o.label}` : o.label,
                      }))}
                      placeholder={t('choose')}
                      emptyText={t('noOptions')}
                      onChange={(next) => onChoose(word.key, next || null)}
                    />
                    {word.value !== null && !chosen.has(word.key) && (
                      <StatusBadge tone="primary">{t('suggested')}</StatusBadge>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </section>
      ))}
    </>
  )
}
