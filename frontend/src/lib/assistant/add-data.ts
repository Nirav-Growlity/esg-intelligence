/** The window that adds bills and spreadsheets (ADR 0040). It keeps what it holds while it is
 * closed, so the person can look something up and come back to it. */
import { create } from 'zustand'

type View =
  | { kind: 'start' }
  | { kind: 'bill'; id: string }
  /** `id` tells one opening of a file from the next. */
  | { kind: 'sheet'; id: string; file: File; siteId: string }

interface AddData {
  open: boolean
  view: View
  /** Files dropped on the assistant, for the window to take in. */
  waiting: File[]
}

const EMPTY: AddData = { open: false, view: { kind: 'start' }, waiting: [] }

export const useAddData = create<AddData>()(() => EMPTY)

const { getState: get, setState: set } = useAddData

export const openAddData = (files: File[] = []) =>
  set({ open: true, waiting: [...get().waiting, ...files] })

export function takeWaiting(): File[] {
  const { waiting } = get()
  if (waiting.length) set({ waiting: [] })
  return waiting
}

export const showStart = () => set({ view: { kind: 'start' } })
export const showBill = (id: string) => set({ view: { kind: 'bill', id } })

/** Opens a spreadsheet, unless another one is still being worked on. */
export function showSheet(file: File, siteId: string): boolean {
  if (get().view.kind === 'sheet') return false
  set({ view: { kind: 'sheet', id: crypto.randomUUID(), file, siteId } })
  return true
}

export const resetAddData = () => set(EMPTY)
