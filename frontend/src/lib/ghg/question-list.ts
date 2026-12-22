import { create } from 'zustand'
import { persist } from 'zustand/middleware'

/** Whether the entry page's question list is folded into its jump button, kept per browser. */
export const useQuestionList = create<{ folded: boolean; setFolded: (folded: boolean) => void }>()(
  persist((set) => ({ folded: false, setFolded: (folded) => set({ folded }) }), {
    name: 'ghg-question-list',
  }),
)
