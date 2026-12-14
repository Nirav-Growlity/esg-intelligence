import { Monitor, Moon, Sun } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { type ThemeChoice, useTheme } from '@/lib/theme'

const NEXT: Record<ThemeChoice, ThemeChoice> = { system: 'light', light: 'dark', dark: 'system' }
const ICON = { system: Monitor, light: Sun, dark: Moon }

export function ThemeToggle() {
  const t = useTranslations('app.theme')
  const { choice, setChoice } = useTheme()
  const Icon = ICON[choice]
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={t(choice)}
      title={t(choice)}
      onClick={() => setChoice(NEXT[choice])}
    >
      <Icon />
    </Button>
  )
}
