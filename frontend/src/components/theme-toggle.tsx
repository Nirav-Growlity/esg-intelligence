import { Monitor, Moon, Sun } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { SwapIcon } from '@/components/swap-icon'
import { Button } from '@/components/ui/button'
import { type ThemeChoice, useTheme } from '@/lib/theme'

const NEXT: Record<ThemeChoice, ThemeChoice> = { system: 'light', light: 'dark', dark: 'system' }

export function ThemeToggle() {
  const t = useTranslations('app.theme')
  const { choice, setChoice } = useTheme()
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={t(choice)}
      title={t(choice)}
      onClick={() => setChoice(NEXT[choice])}
    >
      {/* Three icons as two nested crossfades: dark over the rest, then light over system. */}
      <SwapIcon
        showOn={choice === 'dark'}
        on={<Moon />}
        off={<SwapIcon showOn={choice === 'light'} on={<Sun />} off={<Monitor />} />}
      />
    </Button>
  )
}
