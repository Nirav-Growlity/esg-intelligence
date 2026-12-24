import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

export const MAX_RECENT = 5

interface RecentCustomers {
  /** Ids only, newest first; the names come from the organization list. */
  recent: string[]
  /** The customer the sidebar keeps folded out until another one is opened. */
  openId: string | null
  open: (id: string) => void
  forget: (id: string) => void
}

/** The customers opened last, kept in this browser only (ADR 0039). */
export const useRecentCustomers = create<RecentCustomers>()(
  persist(
    (set) => ({
      recent: [],
      openId: null,
      open: (id) =>
        set(({ recent }) => ({
          openId: id,
          recent: [id, ...recent.filter((other) => other !== id)].slice(0, MAX_RECENT),
        })),
      forget: (id) =>
        set(({ recent, openId }) => ({
          openId: openId === id ? null : openId,
          recent: recent.filter((other) => other !== id),
        })),
    }),
    {
      name: 'admin_recent_customers',
      storage: createJSONStorage(() => localStorage),
      // A new tab starts with nothing folded out.
      partialize: ({ recent }) => ({ recent }),
    },
  ),
)
