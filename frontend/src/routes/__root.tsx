import { createRootRoute, Outlet } from '@tanstack/react-router'
import { Monitor, Moon, Sun } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Toaster } from '@/components/ui/sonner'
import { type ThemeChoice, useTheme } from '@/lib/theme'

const NEXT: Record<ThemeChoice, ThemeChoice> = { system: 'light', light: 'dark', dark: 'system' }
const ICON = { system: Monitor, light: Sun, dark: Moon }
const LABEL = { system: 'System theme', light: 'Light theme', dark: 'Dark theme' }

function ThemeToggle() {
  const { choice, setChoice } = useTheme()
  const Icon = ICON[choice]
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={LABEL[choice]}
      title={LABEL[choice]}
      onClick={() => setChoice(NEXT[choice])}
    >
      <Icon />
    </Button>
  )
}

function RootLayout() {
  return (
    <div className="min-h-svh bg-background">
      <header className="flex h-14 items-center justify-between border-b bg-card px-4">
        {/* CSS picks the variant, so it follows the OS theme without a re-render. */}
        <img src="/growlity-logo.svg" alt="Growlity" className="h-8 dark:hidden" />
        <img src="/growlity-logo-white.svg" alt="Growlity" className="hidden h-8 dark:block" />
        <ThemeToggle />
      </header>
      <main className="mx-auto w-full max-w-5xl p-4">
        <Outlet />
      </main>
      <Toaster />
    </div>
  )
}

export const Route = createRootRoute({ component: RootLayout })
