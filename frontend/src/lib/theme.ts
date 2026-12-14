import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export type ThemeChoice = 'light' | 'dark' | 'system'

interface ThemeState {
  choice: ThemeChoice
  setChoice: (choice: ThemeChoice) => void
}

const darkQuery = () => window.matchMedia('(prefers-color-scheme: dark)')

export function resolveTheme(choice: ThemeChoice): 'light' | 'dark' {
  if (choice !== 'system') return choice
  return darkQuery().matches ? 'dark' : 'light'
}

function apply(choice: ThemeChoice) {
  document.documentElement.classList.toggle('dark', resolveTheme(choice) === 'dark')
}

export const useTheme = create<ThemeState>()(
  persist(
    (set) => ({
      choice: 'system',
      setChoice: (choice) => {
        apply(choice)
        set({ choice })
      },
    }),
    {
      name: 'theme',
      onRehydrateStorage: () => (state) => apply(state?.choice ?? 'system'),
    },
  ),
)

darkQuery().addEventListener('change', () => apply(useTheme.getState().choice))
