import { Autocomplete } from '@base-ui/react/autocomplete'
import { Check, Languages, Lock, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { useLocale, useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { errorMessage } from '@/lib/errors'
import type { FeatureState } from '@/lib/access'
import { type Language, LANGUAGES } from '@/lib/locale'
import { useChangeLocale } from '@/lib/locale-store'

// Today's search matches the English name, the native name or the code (LanguageSelector.tsx).
function matches(language: Language, query: string) {
  const q = query.trim().toLowerCase()
  return (
    !q ||
    language.name.toLowerCase().includes(q) ||
    language.nativeName.toLowerCase().includes(q) ||
    language.code.includes(q)
  )
}

/** The header's language switch (Header/LanguageSelector.tsx). Locked, it only says who can turn
 * Language Translation on. */
export function LanguagePicker({ locked }: { locked: boolean }) {
  const t = useTranslations('app.language')
  const current = useLocale()
  const changeLocale = useChangeLocale()
  const [open, setOpen] = useState(false)

  const choose = async (language: Language) => {
    setOpen(false)
    if (language.code === current) return
    try {
      await changeLocale(language.code)
    } catch (error) {
      toast.error(errorMessage(error, t('changeFailed')))
    }
  }

  const button = {
    variant: 'ghost',
    size: 'icon',
    'aria-label': t('label'),
    title: t('label'),
  } as const

  if (locked) {
    return (
      <Button {...button} className="relative" onClick={() => toast.info(t('locked'))}>
        <Languages />
        <Lock
          aria-hidden
          className="absolute right-1 bottom-1 size-2.5! rounded-full bg-background text-muted-foreground"
        />
      </Button>
    )
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger render={<Button {...button} />}>
        <Languages />
      </PopoverTrigger>
      <PopoverContent align="end" className="w-72 gap-0 overflow-hidden p-0">
        <Autocomplete.Root
          items={LANGUAGES}
          filter={matches}
          itemToStringValue={(language: Language) => language.name}
          inline
          open
          autoHighlight
        >
          <div className="flex h-10 items-center gap-2 border-b px-3">
            <Search className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            <Autocomplete.Input
              aria-label={t('search')}
              placeholder={t('search')}
              className="h-full flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
            />
          </div>
          <Autocomplete.Empty className="px-3 py-6 text-center text-sm text-muted-foreground empty:p-0">
            {t('empty')}
          </Autocomplete.Empty>
          <Autocomplete.List className="max-h-80 overflow-y-auto overscroll-contain p-1 empty:p-0">
            {(language: Language) => {
              const active = language.code === current
              return (
                <Autocomplete.Item
                  key={language.code}
                  value={language}
                  onClick={() => void choose(language)}
                  data-current={active ? '' : undefined}
                  className="flex cursor-default items-center gap-2 rounded-md px-2.5 py-1.5 text-sm outline-none select-none data-current:font-medium data-highlighted:bg-accent data-highlighted:text-accent-foreground"
                >
                  <span lang={language.code} className="grid min-w-0 flex-1 leading-tight">
                    <span className="truncate">{language.name}</span>
                    <span className="truncate text-xs text-muted-foreground">
                      {language.nativeName}
                    </span>
                  </span>
                  <span className="font-mono text-[10px] text-muted-foreground uppercase">
                    {language.code}
                  </span>
                  <Check
                    className={active ? 'size-3.5 text-primary' : 'invisible size-3.5'}
                    aria-hidden
                  />
                </Autocomplete.Item>
              )
            }}
          </Autocomplete.List>
        </Autocomplete.Root>
      </PopoverContent>
    </Popover>
  )
}

/** The `translation` feature: hidden hides the switch, locked shows it with a lock. Unless it is
 * on, the org's pages go back to English (UserLayout.tsx:79-93). */
export function LanguageSwitch({ state }: { state: FeatureState }) {
  const current = useLocale()
  const changeLocale = useChangeLocale()
  const off = state !== 'enabled'

  useEffect(() => {
    if (off && current !== 'en') void changeLocale('en').catch(() => undefined)
    // changeLocale is a new function each render; the reset depends on the state alone.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [off, current])

  if (state === 'hidden') return null
  return <LanguagePicker locked={state === 'locked'} />
}
