/** The window that adds bills and spreadsheets (ADR 0040). It keeps what it holds while it is
 * closed, so the person can look something up and come back to it. */
import { create } from 'zustand'

/** A spreadsheet, with the site chosen when it was added. `id` tells one adding from the next. */
export interface SheetFile {
  id: string
  file: File
  siteId: string
}

type View =
  | { kind: 'start' }
  | { kind: 'bill'; id: string }
  /** All spreadsheets on one screen (ADR 0041). `closed`: their entries are being added. */
  | { kind: 'sheets'; id: string; files: readonly SheetFile[]; closed: boolean }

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

/** Puts a spreadsheet beside those on the screen, unless their entries are being added. */
export function showSheet(file: File, siteId: string): boolean {
  const { view } = get()
  const next: SheetFile = { id: crypto.randomUUID(), file, siteId }
  if (view.kind !== 'sheets') {
    set({ view: { kind: 'sheets', id: next.id, files: [next], closed: false } })
    return true
  }
  if (view.closed) return false
  set({ view: { ...view, files: [...view.files, next] } })
  return true
}

/** From the first batch on, no other file can join. */
export function closeSheets() {
  const { view } = get()
  if (view.kind === 'sheets') set({ view: { ...view, closed: true } })
}

export const resetAddData = () => set(EMPTY)
