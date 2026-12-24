import { createContext } from 'react'

/** From a spreadsheet to its entries. */
export const STEPS = ['columns', 'words', 'entries'] as const
export type SheetStep = (typeof STEPS)[number]

/** Says what is being waited for to the one status line that stays: a line that comes with its
 * text is not read out. */
export const Announce = createContext<(text: string) => void>(() => undefined)
