/** A person's spreadsheets on their way to entries (ADR 0041): every sheet of every file is read by
 * itself, its rows become entries, and what needs a person comes out as one list of questions. The
 * screen only shows this state and sends back what the person does. */
import { createStore } from 'zustand/vanilla'

import type {
  SheetAnswer,
  SheetColumns,
  SheetColumnsIn,
  SheetReads,
  SheetSample,
} from '@/api/generated/model'
import { applyAirportDistance, cellOptions, rowErrors, rowYear } from '@/lib/ghg/bulk'
import { type GridRow, newRow } from '@/lib/ghg/bulk-rows'
import {
  asText,
  type FormConfig,
  type FormField,
  isRequired,
  isVisible,
  type Option,
  type Values,
} from '@/lib/ghg/form-engine'
import { FIRST_ENTRY_YEAR } from '@/lib/ghg/place'
import { isProtocol } from '@/lib/ghg/questions'
import { calendarNow } from '@/lib/period'

import { addUp, tooFar } from './add-up'
import { type DayOrder, type Mark, readHeadingMonth, yearsNamed } from './cells'
import { type Cell, openFile, type Sheet, SheetFileError } from './file'
import {
  bareWeight,
  datesOrder,
  emptyLayout,
  entriesOf,
  fieldsToMatch,
  firstAmount,
  isHeaded,
  type Layout,
  layoutFrom,
  missing,
  mixedUnits,
  monthInTitles,
  namesRules,
  otherUnits,
  rowsOnly,
  SAMPLE_ROWS,
  sampleOf,
  scaledColumns,
  type SheetEntries,
  sheetFields,
  tripsAsked,
  undecidedAmount,
  undecidedDate,
  unnamedMonths,
  unusedColumns,
  viewFor,
  withAmounts,
  withFreightDistance,
  withoutNames,
  withoutRoutes,
  withoutUnnamed,
  withUnits,
  yearInFileName,
  yearInTitles,
} from './layout'
import { type ReadTotals, repeatsOf } from './repeats'
import {
  asksCountry,
  buildRows,
  type BuiltRow,
  type Choice,
  LEAVE_OUT,
  sheetGrid,
  SITE,
  type SheetSite,
  withoutPlaces,
  type Word,
} from './rows'
import { type Batch, batchesOf, type Outcome, sendBatch } from './save'
import { hasNoAmounts, isPivot, sectionsOf } from './sections'
import { suggest } from './suggest'
import { isUnitField, unitNamed } from './units'

/** More different names than this in a list's column: it is the wrong column. */
const MAX_NAMES = 400
/** Requests that hold a server thread while Claude works (ADR 0041). */
const AT_ONCE = 4
/** Where a yearly total goes (ADR 0041, decision 7). */
const YEARLY_MONTH = '4'
/** The server's limits for remembering (backend/assistant/operations.py). */
const MAX_ANSWERS = 500
const MAX_TEXT = 200
const MAX_VALUE = 300
/** Of a read's items, those that are listed one by one. */
const MAX_PARTS = 40
/** How many there are of something, when the sheet doesn't say: a row is one trip or one stay. */
const COUNTS = ['no_of_passenger', 'no_of_rooms']

type YearRows = ReadonlyMap<number, GridRow[]>

type Suggest = Parameters<typeof suggest>

export interface WorkDeps {
  question: (sample: SheetSample) => Promise<SheetReads>
  columns: (data: SheetColumnsIn) => Promise<SheetColumns>
  words: Suggest[2]
  /** The form of a year, or `null` when that year has none. */
  form: (code: string, year: number) => Promise<FormConfig | null>
  /** The methods a category's rows can be added with. */
  methods: (code: string, year: number) => Promise<string[]>
  /** The site months that already hold entries. */
  filled: (code: string, year: number) => Promise<{ siteId: string; month: number }[]>
  distance: (origin: string, destination: string) => Promise<number | null>
  remembered: () => Promise<readonly SheetAnswer[]>
  remember: (answers: SheetAnswer[]) => Promise<unknown>
  sites: readonly SheetSite[]
  /** The year to look for a form in when the file names none. */
  year: number
  labels: {
    site: string
    year: string
    month: string
    remark: (from: { file: string; sheet: string; rows: number }) => string
  }
  open?: typeof openFile
  send?: (batch: Batch, code: string, methodology?: string) => Promise<Outcome>
}

/** Why a sheet, or one read of it, makes no entry. */
export type Why =
  | {
      why:
        | 'totals'
        | 'other'
        | 'noAmounts'
        | 'failed'
        | 'columnsFailed'
        | 'formFailed'
        | 'question'
        | 'method'
        | 'fill'
        | 'amount'
        | 'scaled'
        | 'unnamedMonth'
        | 'trips'
        | 'noEntries'
        | 'noYear'
        | 'mixed'
    }
  | { why: 'otherUnit'; written: string; wanted: string }
  | { why: 'tooManyNames'; field: string; count: number }

type QuestionKind =
  'site' | 'year' | 'month' | 'order' | 'mark' | 'weight' | 'trips' | 'count' | 'filled' | 'word'

export interface Question {
  key: string
  kind: QuestionKind
  /** What the file says: the word, a heading, or the name of the sheet or file it is about. */
  text: string
  value: string | null
  /** Nobody needs to look at it. */
  sure: boolean
  /** Only a person can answer it. It stays so once they have, and keeps its place. */
  isPersons: boolean
  /** How many of the file's rows wait for it. */
  rows: number
  code?: string
  /** For a word: its list's name, the answer it depends on, and where it comes from. */
  field?: string
  of?: string
  from?: Word['from']
  years?: string
  options?: Option[]
  /** The date or amount that reads two ways. */
  example?: Cell
}

interface Amount {
  unit: string
  total: number
}

export interface Part {
  /** An item, or else a month. */
  label?: string
  year?: number
  month?: number
  totals: Amount[]
}

/** One read of a sheet: what it adds. */
export interface Group {
  id: string
  file: string
  sheet: string
  /** Where it begins, when its sheet holds several tables. */
  fromRow?: number
  name: string
  code: string
  methodology: string
  /** Its names are still being matched. */
  matching: boolean
  namesFailed: boolean
  ticked: boolean
  /** The read that already holds its amounts, by name; empty for the others together. */
  repeats?: string
  /** The read that takes the same rows for the same thing. */
  sameRows?: string
  /** The file's rows it was made from. */
  rows: number
  /** How many of them took their month, year or site from above. */
  fromAbove: number
  entries: number
  issues: number
  totals: Amount[]
  parts: Part[]
  moreParts: number
  edited: boolean
}

export interface OutSheet {
  key: string
  file: string
  sheet: string
  fromRow?: number
  name: string
  why: Why
  /** The whole sheet, or the one read of it. */
  tableId: string
  readId?: string
}

export type RowReason = 'totals' | 'hidden' | 'empty' | 'formless' | 'skipped' | 'tooFar' | 'other'

export interface OutRows {
  key: string
  file: string
  sheet: string
  rows: Partial<Record<RowReason, number[]>>
  /** Headings of columns of numbers that nothing uses. */
  columns: string[]
}

/** What the views of one read's columns and rows show. */
export interface ReadDetail {
  id: string
  file: string
  sheetName: string
  sheet: Sheet
  layout: Layout | null
  fields: readonly FormField[]
  code: string
  methodology: string
  formYear: number
  loading: boolean
  why: Why | null
  grids: ReadonlyMap<number, FormConfig>
  rows: YearRows
  /** By year the site months that held entries when the file was read. */
  filled: ReadonlyMap<number, ReadonlySet<string>>
  edited: boolean
}

export interface WorkFile {
  id: string
  name: string
  fault: SheetFileError['fault'] | null
}

export interface WorkState {
  files: WorkFile[]
  /** Null once every sheet is read. */
  reading: { done: number; count: number } | null
  /** The rows of all sheets that make entries. */
  rows: number
  questions: Question[]
  matched: Question[]
  /** The keys of the questions that keep the entries from being added. */
  open: string[]
  groups: Group[]
  outSheets: OutSheet[]
  outRows: OutRows[]
  details: ReadonlyMap<string, ReadDetail>
  /** What pressing Add would add, and what needs putting right first. */
  ready: number
  issues: number
  /** Whether the months that hold entries are being looked up, or could not be. */
  checking: boolean
  checkFailed: boolean
  /** `rest`: something was sent, so only the rows that are left can still change. */
  phase: 'check' | 'adding' | 'rest' | 'done'
  saving: { done: number; count: number } | null
}

export interface Added {
  added: number
  refused: number
  /** Something other than the rows was in the way. */
  stopped?: { error: unknown; unsure: boolean }
}

interface Answer {
  value: string | null
  label?: string
}

type Ask = Omit<Question, 'rows' | 'isPersons'> & {
  /** Whether a person only has to look at it. */
  guessed: boolean
}

interface Base {
  sheet: Sheet
  layout: Layout
  found: SheetEntries
  asks: Ask[]
  siteId: string
  yearOpen: boolean
}

interface Made {
  words: Word[]
  asks: Ask[]
  rows: YearRows
  formless: number[]
  skipped: number[]
  tooFar: number[]
  fileRows: number
  /** What each row is about, to tell two reads of one purchase; none while that is open. */
  about: ReadonlySet<string> | null
  open: boolean
}

interface Summed {
  entries: number
  issues: number
  totals: Amount[]
  parts: Part[]
  moreParts: number
  unit: string
  byMonth: ReadonlyMap<string, number>
}

interface Read {
  id: string
  name: string
  code: string
  methodology: string
  /** The columns with its main amount. */
  amounts: number[]
  /** The sheet without the rows of other reads. */
  sheet: Sheet
  /** Whether the sites it seemed to name are none. */
  placeless: boolean
  state: 'matching' | 'names' | 'ready' | 'out'
  why: Why | null
  formYear: number
  fields: ReturnType<typeof sheetFields>
  layout: Layout | null
  /** Tells an older try's late answer from this one's. */
  attempt: number
  run: number
  seen: Map<string, Word>
  namesFailed: boolean
  base: Base | null
  grids: Map<number, FormConfig>
  made: Made | null
  /** Rows the person changed, or that stay after something was sent. */
  own: YearRows | null
  summed: Summed | null
  tick: boolean | null
}

interface Table {
  unused?: { of: Layout[]; headings: string[] }
  id: string
  file: FileWork
  sheet: Sheet
  fromRow?: number
  state: 'reading' | 'read' | 'failed'
  out: Why | null
  reads: Read[]
  /** Rows that belong to no read, by their numbers in the file. */
  unread: number[]
}

interface FileWork {
  id: string
  file: File
  siteId: string
  opening: boolean
  fault: SheetFileError['fault'] | null
}

export type Work = ReturnType<typeof createWork>

const plain = (text: string) => text.trim().toLowerCase().replace(/\s+/g, ' ')
const optionName = (option: Option) =>
  option.group ? `${option.group} - ${option.label}` : option.label
/** A row's site and month, as the months that hold entries are kept. */
export const monthKey = (values: Values) =>
  `${asText(values[SITE] ?? '')} ${asText(values.month ?? '')}`
const formKey = (code: string, year: number) => `${code}|${year}`

/** Runs so many at a time, the others in their order. */
function limiter(most: number) {
  let running = 0
  const waiting: (() => void)[] = []
  return async <T>(task: () => Promise<T>): Promise<T> => {
    if (running < most) running++
    else await new Promise<void>((go) => waiting.push(go))
    try {
      return await task()
    } finally {
      const next = waiting.shift()
      if (next) next()
      else running--
    }
  }
}

const EMPTY: WorkState = {
  files: [],
  reading: null,
  rows: 0,
  questions: [],
  matched: [],
  open: [],
  groups: [],
  outSheets: [],
  outRows: [],
  details: new Map(),
  ready: 0,
  issues: 0,
  checking: false,
  checkFailed: false,
  phase: 'check',
  saving: null,
}

export function createWork(deps: WorkDeps) {
  const store = createStore<WorkState>(() => EMPTY)
  const open = deps.open ?? openFile
  const send = deps.send ?? sendBatch
  const four = limiter(AT_ONCE)
  /** Once the window is left, what still waits is not sent. */
  const gate = <T>(task: () => Promise<T>) =>
    four(() => (dead ? Promise.reject<T>(new Error('closed')) : task()))
  // SheetJS holds the page while it opens a file, so they go one after the other.
  const oneFile = limiter(1)

  const files: FileWork[] = []
  const tables: Table[] = []
  const given = new Map<string, Answer>()
  const guesses = new Map<string, Choice & { label?: string }>()
  const remembered = new Map<string, string>()
  const forms = new Map<string, Promise<FormConfig | null>>()
  const grids = new Map<string, FormConfig>()
  const held = new Map<string, ReadonlySet<string> | 'failed' | 'asked'>()
  const queues = new Map<string, Promise<unknown>>()
  let phase: WorkState['phase'] = 'check'
  let saving: WorkState['saving'] = null
  let dead = false
  let sawAll = false
  /** The reads being made anew, which adding waits for. */
  const settling = new Set<Promise<void>>()

  const recalled = deps
    .remembered()
    .then((answers) => {
      for (const { question, field, text, value } of answers) {
        remembered.set(JSON.stringify([question, field, text, '']), value)
      }
    })
    .catch(() => undefined)

  const reads = () => tables.flatMap((table) => table.reads)
  const tableOf = (read: Read) => tables.find((table) => table.reads.includes(read))
  const readBy = (id: string) => reads().find((read) => read.id === id)
  const rowsOf = (read: Read): YearRows => read.own ?? read.made?.rows ?? new Map()

  // Answers

  /** One question for a word, whatever year or read asks it. A blank depends on what stands
   * beside it. */
  const baseOf = (code: string, { field, text, of }: Word) =>
    JSON.stringify([field.id === SITE ? '' : code, field.id, plain(text), text ? '' : of])
  /** The same for this one list of options only. */
  const ownOf = (code: string, word: Word) => `${code}/${word.key}`

  /** The answer among a word's own options: lists differ by year. */
  const fit = ({ value, label }: Answer, { options }: Word): string | null | undefined => {
    if (value === null || value === LEAVE_OUT) return value
    const found =
      options.find((o) => asText(o.value) === value) ??
      (label === undefined ? undefined : options.find((o) => plain(optionName(o)) === plain(label)))
    return found && asText(found.value)
  }

  const answered = (code: string, word: Word): Choice | undefined => {
    for (const key of [ownOf(code, word), baseOf(code, word)]) {
      const answer = given.get(key)
      const value = answer && fit(answer, word)
      if (value !== undefined) return { value, sure: true }
    }
    return undefined
  }
  const unaided = (code: string, word: Word): Choice | undefined => {
    const base = baseOf(code, word)
    const kept = word.text ? remembered.get(base) : undefined
    const known = kept === undefined ? undefined : fit({ value: kept }, word)
    if (known !== undefined) return { value: known, sure: true }
    const own = guesses.get(ownOf(code, word))
    if (own) return own
    const alike = guesses.get(base)
    const value = alike && fit(alike, word)
    return alike && value !== undefined ? { value, sure: alike.sure } : undefined
  }
  const resolve = (code: string, word: Word) => answered(code, word) ?? unaided(code, word)

  // From files to reads

  function addFiles(added: readonly { id: string; file: File; siteId: string }[]) {
    if (phase !== 'check') return
    const fresh = added.filter(({ id }) => !files.some((known) => known.id === id))
    for (const { id, file, siteId } of fresh) {
      const next: FileWork = { id, file, siteId, opening: true, fault: null }
      files.push(next)
      void oneFile(() => openOne(next))
    }
    if (fresh.length) publish()
  }

  async function openOne(file: FileWork) {
    try {
      const sheets = await open(file.file)
      if (dead) return
      sheets.forEach((sheet, s) => {
        let last = 0
        const parts = sectionsOf(sheet)
        parts.forEach((part, n) => {
          // A later part begins with the titles from the top of the sheet.
          const fromRow = part.rows.find((row) => row.number > last)?.number
          last = part.rows.at(-1)?.number ?? last
          const table: Table = {
            id: `${file.id}/${s}/${n}`,
            file,
            sheet: part,
            ...(parts.length > 1 ? { fromRow } : {}),
            state: 'reading',
            out: null,
            reads: [],
            unread: [],
          }
          tables.push(table)
          void readTable(table)
        })
      })
    } catch (error) {
      file.fault = error instanceof SheetFileError ? error.fault : 'unreadable'
    }
    file.opening = false
    publish()
  }

  async function readTable(table: Table) {
    table.state = 'reading'
    table.out = null
    const leave = (out: Why, state: Table['state'] = 'read') => {
      table.out = out
      table.state = state
      publish()
    }
    if (isPivot(table.sheet)) {
      leave({ why: 'totals' })
      return
    }
    if (hasNoAmounts(table.sheet) && !namesAirports(table.sheet)) {
      leave({ why: 'noAmounts' })
      return
    }
    let found: SheetReads
    try {
      found = await gate(() => deps.question(sampleOf(table.sheet, table.file.file.name)))
      if (found.error) throw new Error(found.error)
    } catch {
      if (!dead) leave({ why: 'failed' }, 'failed')
      return
    }
    if (dead) return
    if (found.kind !== 'entries' || !found.reads.length) {
      leave({ why: found.kind === 'totals' ? 'totals' : 'other' })
      return
    }
    table.state = 'read'
    const { rows } = table.sheet
    // Of a longer sheet nobody has said whose its other rows are.
    const whole = rows.length <= SAMPLE_ROWS
    if (!whole && isMixed(found.reads)) {
      leave({ why: 'mixed' })
      return
    }
    const byRow = whole ? found.reads.filter((read) => read.rows.length) : []
    const listed = byRow.flatMap((read) => read.rows)
    const columnsByRow = byRow.flatMap((read) => read.columns)
    const first = listed.length
      ? firstAmount(table.sheet, columnsByRow, Math.min(...listed))
      : rows.length
    const seen = new Set<number>()
    for (const { questionCode, methodology, name, columns, rows: own } of found.reads) {
      const amounts = whole ? columns : columns.filter((c) => !seen.has(c))
      if (!amounts.length) continue
      columns.forEach((c) => seen.add(c))
      const read = newRead(table, questionCode, methodology)
      read.name = name
      read.amounts = amounts
      if (whole && own.length) read.sheet = rowsOnly(table.sheet, own, first)
    }
    const all = found.reads.some((read) => !read.rows.length)
    table.unread = rows.flatMap(({ number }, n) =>
      !all && n >= first && !listed.includes(n) ? [number] : [],
    )
    table.reads.forEach((read) => void match(read))
    publish()
  }

  function newRead(table: Table, code: string, methodology: string): Read {
    const read: Read = {
      id: `${table.id}/${table.reads.length}`,
      name: '',
      code,
      methodology,
      amounts: [],
      sheet: table.sheet,
      placeless: false,
      state: 'matching',
      why: null,
      formYear: deps.year,
      fields: [],
      layout: null,
      attempt: 0,
      run: 0,
      seen: new Map(),
      namesFailed: false,
      base: null,
      grids: new Map(),
      made: null,
      own: null,
      summed: null,
      tick: null,
    }
    table.reads.push(read)
    return read
  }

  function formOf(code: string, year: number) {
    const key = formKey(code, year)
    const known = forms.get(key)
    if (known) return known
    const asked = deps.form(code, year)
    forms.set(key, asked)
    asked.catch(() => forms.delete(key))
    return asked
  }

  /** The form of this year, else of the nearest one before that has any, to match columns by. */
  async function anyForm(code: string, year: number) {
    for (const y of new Set([year, deps.year, calendarNow().year, calendarNow().year - 1])) {
      const form = await formOf(code, y)
      if (form) return { form, year: y }
    }
    return null
  }

  const leaveOut = (read: Read, why: Why) => {
    read.state = 'out'
    read.why = why
    read.made = null
    read.summed = null
    publish()
  }

  /** Which column fills what, from the entry type on. */
  async function match(read: Read) {
    const table = tableOf(read)
    if (!table) return
    const attempt = ++read.attempt
    const stale = () => dead || read.attempt !== attempt || phase !== 'check'
    Object.assign(read, {
      state: 'matching',
      why: null,
      layout: null,
      seen: new Map(),
      namesFailed: false,
      base: null,
      made: null,
      own: null,
      summed: null,
    })
    publish()
    const done = (why: Why | null) => {
      if (stale()) return
      if (why) leaveOut(read, why)
      settleTable(table)
    }
    if (!read.code) {
      done({ why: 'question' })
      return
    }
    try {
      const { file } = table
      const { sheet } = read
      const named = yearInTitles(sheet, emptyLayout(sheet), file.file.name)
      const said = given.get(`year:${file.id}`)?.value
      const wanted = Math.min(
        Number.parseInt(named ?? said ?? '', 10) || deps.year,
        calendarNow().year,
      )
      const form = await anyForm(read.code, wanted)
      if (stale()) return
      if (!form) {
        done({ why: 'noYear' })
        return
      }
      read.formYear = form.year
      if (isProtocol(read.code) && !read.methodology) {
        const methods = await deps.methods(read.code, form.year)
        if (stale()) return
        if (methods.length !== 1) {
          done({ why: 'method' })
          return
        }
        read.methodology = methods[0]
      }
      read.fields = sheetFields(form.form, read.methodology || undefined)
      const others = table.reads.filter((r) => r !== read).flatMap((r) => r.amounts)
      const found = await gate(() =>
        deps.columns({
          sample: sampleOf(sheet, file.file.name),
          question: read.code,
          fields: fieldsToMatch(form.form, read.fields.slice(0, 60), form.year),
          amounts: read.amounts,
          others: [...new Set(others)].filter((c) => !read.amounts.includes(c)),
          name: read.name,
        }),
      )
      if (stale()) return
      if (found.error) {
        read.layout = emptyLayout(sheet)
        done({ why: 'columnsFailed' })
        return
      }
      const taken = withAmounts(layoutFrom(found, sheet, read.fields), read.fields, read.amounts)
      const whole = withoutRoutes(sheet, withFreightDistance(sheet, taken, read.fields))
      const dated = withoutUnnamed(sheet, withoutNames(sheet, whole, read.fields))
      // Named after one of its rows, it would tell what the others are about.
      if (sheet === table.sheet && !isHeaded(sheet, dated, read.name)) read.name = ''
      read.layout = withoutPlaces(sheet, dated, deps.sites)
      read.placeless = read.layout !== dated
      done(null)
    } catch {
      if (!stale()) {
        read.layout ??= read.fields.length ? emptyLayout(read.sheet) : null
        done({ why: read.fields.length ? 'columnsFailed' : 'formFailed' })
      }
    }
  }

  /** The reads of one sheet know each other's columns, so they go on together. */
  function settleTable(table: Table) {
    if (table.reads.some((read) => read.state === 'matching' && !read.layout)) return
    for (const read of table.reads) {
      if (read.layout && read.why?.why !== 'columnsFailed') settle(read)
    }
  }

  // From a read to its entries

  function baseFor(read: Read, table: Table): Base | Why {
    const { layout: own, fields } = read
    if (!own) return { why: 'columnsFailed' }
    // Reads with rows of their own are no tables beside each other.
    const layouts = table.reads.flatMap((r) => (r.sheet === read.sheet && r.layout) || [])
    const sheet = viewFor(read.sheet, layouts, layouts.indexOf(own))
    const { file } = table
    const used = (use: string) => own.uses.includes(use)
    const months = used('@month_amount')
    if (months && !own.monthAmountsFill) return { why: 'fill' }
    const amount =
      months ||
      fields.some((f) => f.type === 'number' && used(f.id)) ||
      (used('origin_airport') && used('destination_airport'))
    if (!amount) return { why: 'amount' }
    if (scaledColumns(sheet, own, fields).length) return { why: 'scaled' }
    const [unit] = otherUnits(sheet, own, fields).values()
    if (unit as typeof unit | undefined) return { why: 'otherUnit', ...unit }
    const mixed = mixedUnits(sheet, own, fields)
    if (mixed) return { why: 'otherUnit', ...mixed }
    if (unnamedMonths(sheet, own).length) return { why: 'unnamedMonth' }

    const asks: Ask[] = []
    const ask = (kind: QuestionKind, about: string, over: Partial<Ask>, fallback?: string) => {
      const key = `${kind}:${about}`
      const value = given.get(key)?.value ?? fallback ?? null
      asks.push({
        key,
        kind,
        text: '',
        sure: false,
        guessed: fallback !== undefined,
        ...over,
        value,
      })
      return value
    }
    const gaps = missing(sheet, own)
    const siteId = gaps.site
      ? (ask(
          'site',
          file.id,
          {
            text: file.file.name,
            sure: Boolean(file.siteId) || (deps.sites.length === 1 && !read.placeless),
          },
          file.siteId || (deps.sites.length === 1 ? deps.sites[0].id : undefined),
        ) ?? '')
      : ''
    const titled = yearInTitles(sheet, own, file.file.name)
    const { name } = file.file
    const about = { text: table.sheet.name, sure: !namesRules(sheet, own) }
    const year =
      (!gaps.year
        ? titled
        : titled === null
          ? ask('year', file.id, { text: name }, yearInFileName(name) ?? undefined)
          : ask('year', table.id, about, titled)) ?? ''
    const named = monthInTitles(sheet, own)
    // A column headed by a year holds a yearly total too.
    const yearly = own.uses.some((use, c) => {
      const heading = use === '@month_amount' && sheet.rows.at(own.header)?.cells[c]
      return heading && !readHeadingMonth(heading) && yearsNamed([heading.text]).length === 1
    })
    const month =
      gaps.month || yearly
        ? named === null
          ? ask('month', file.id, { text: file.file.name }, YEARLY_MONTH)
          : ask('month', table.id, { text: table.sheet.name, sure: true }, String(named))
        : null
    const written = datesOrder(sheet, own)
    const order =
      written === 'either'
        ? ask('order', table.id, {
            text: table.sheet.name,
            example: undecidedDate(sheet, own),
          })
        : written
    const twoWays = undecidedAmount(sheet, own, fields)
    const mark = twoWays
      ? ask('mark', table.id, { text: table.sheet.name, example: twoWays })
      : null
    const bare = bareWeight(sheet, own, fields)
    const weight = bare && ask('weight', read.id, { text: bare.text })
    const trips = tripsAsked(sheet, own, fields)
    if (trips !== null && ask('trips', read.id, { text: trips }) === 'all') return { why: 'trips' }

    const layout = withUnits(sheet, own, fields)
    if (bare && weight) layout.printed[bare.field] = weight
    const found = entriesOf(sheet, layout, fields, {
      year,
      month: month ?? YEARLY_MONTH,
      order: (order as DayOrder | null) ?? 'day',
      mark: (mark as Mark | null) ?? undefined,
    })
    return { sheet, layout, found, asks, siteId, yearOpen: gaps.year && !year }
  }

  async function gridsFor(read: Read, { found }: Base) {
    const now = calendarNow().year
    const years = new Set(
      found.entries
        .map((entry) => entry.year ?? read.formYear)
        .filter((year) => year >= FIRST_ENTRY_YEAR && year <= now),
    )
    const out = new Map<number, FormConfig>()
    await Promise.all(
      [...years].map(async (year) => {
        const form = await formOf(read.code, year)
        if (!form) return
        const key = `${formKey(read.code, year)}|${read.methodology}`
        const grid =
          grids.get(key) ??
          sheetGrid(form, deps.sites, year, deps.labels, read.methodology || undefined)
        grids.set(key, grid)
        out.set(year, grid)
      }),
    )
    return out
  }

  /** The rows with every answer there is. An answer can open another list, which may have one. */
  function build(read: Read, base: Base) {
    const choices = new Map<string, Choice>()
    const learn = (word: Word) => {
      const choice = resolve(read.code, word)
      if (choice) choices.set(word.key, choice)
      return Boolean(choice)
    }
    read.seen.forEach(learn)
    for (;;) {
      const built = buildRows({
        sheet: base.sheet,
        fields: read.fields,
        entries: base.found.entries,
        grids: read.grids,
        layout: base.layout,
        sites: deps.sites,
        siteId: base.siteId,
        methodology: read.methodology || undefined,
        choices,
      })
      let more = false
      for (const word of built.words) {
        read.seen.set(word.key, word)
        if (!choices.has(word.key) && learn(word)) more = true
      }
      if (!more) return built
    }
  }

  /** What is wrong with a row besides the answers that are still open: those its lists wait for. */
  function faults(grid: FormConfig, values: Values, year: number, waits: boolean) {
    const wrong = Object.keys(rowErrors(grid, values, rowYear(values, year)))
    if (!waits) return wrong
    return wrong.filter((id) => {
      if (id === 'month') return values.month === null
      const field = grid.fields.find((f) => f.id === id)
      return field?.type === 'number' && values[id] !== null
    })
  }

  function hasIssue(read: Read, year: number, { values, sentIn, serverError }: GridRow): boolean {
    const grid = read.grids.get(year)
    const waits = Boolean(read.made?.open) && !read.own
    if (serverError) return true
    return !sentIn && grid !== undefined && faults(grid, values, year, waits).length > 0
  }

  async function make(read: Read, base: Base): Promise<Made> {
    const built = build(read, base)
    const asks = new Map(base.asks.map((ask) => [ask.key, ask]))
    const waits =
      base.yearOpen ||
      base.asks.some((ask) => ask.kind === 'site' && ask.value === null) ||
      built.words.some((word) => word.value === null)
    const siteText = new Map(base.found.entries.map((entry) => [entry.row, entry.site]))
    const far: number[] = []
    const fileRows = new Set<number>()
    const about = new Set<string>()
    let clear = !waits
    const out = new Map<number, GridRow[]>()

    for (const [year, list] of built.rows) {
      const grid = read.grids.get(year)
      if (!grid) continue
      const lists = grid.fields.filter(
        (f) => f.type === 'select' && f.id !== SITE && f.id !== 'source' && !isUnitField(f.id),
      )
      const single: BuiltRow[] = []
      for (const row of list) {
        const values = counted(read, grid, await withDistance(row.values, grid), year, asks)
        row.rows.forEach((n) => fileRows.add(n))
        if (tooFar(read.code, values)) {
          far.push(...row.rows)
          continue
        }
        if (lists.some((f) => values[f.id] === null && isRequired(grid, f, values, year))) {
          clear = false
        }
        about.add(JSON.stringify([row.rows, lists.map((f) => values[f.id])]))
        // Two sites that are both still open are not one site.
        const unnamed = values[SITE] === null ? siteText.get(row.rows[0]) : undefined
        single.push({ ...row, values: unnamed ? { ...values, [SITE]: `?${unnamed}` } : values })
      }
      const sums = addUp(single, read.code, (v) => !faults(grid, v, year, waits).length)
      out.set(
        year,
        sums.map(({ rows, values }) => {
          const site = values[SITE]
          return newRow(
            remarked(
              read,
              grid,
              {
                ...values,
                [SITE]: typeof site === 'string' && site.startsWith('?') ? null : site,
              },
              rows.length,
            ),
            rows.length === 1 ? rows[0] : undefined,
          )
        }),
      )
    }
    return {
      words: built.words,
      asks: [...asks.values()],
      rows: out,
      formless: built.formless,
      skipped: built.skipped,
      tooFar: far,
      fileRows: fileRows.size - new Set(far).size,
      about: clear ? about : null,
      open: waits,
    }
  }

  const routes = new Map<string, Promise<number | null>>()
  /** A flight's distance from its airports. The form's own sum is passengers by distance, which
   * an amount beside them would override. */
  async function withDistance(values: Values, grid: FormConfig): Promise<Values> {
    if (!values.origin_airport || !values.destination_airport) return values
    const next = await applyAirportDistance(values, (from, to) => {
      const key = `${from} ${to}`
      const known = routes.get(key) ?? deps.distance(from, to)
      routes.set(key, known)
      return known
    })
    if (grid.fields.some((f) => f.id === 'consumption')) return next
    return Object.fromEntries(Object.entries(next).filter(([id]) => id !== 'consumption'))
  }

  /** One passenger or room a row, unless the sheet or the person says otherwise. */
  function counted(
    read: Read,
    grid: FormConfig,
    values: Values,
    year: number,
    asks: Map<string, Ask>,
  ): Values {
    let next = values
    for (const id of COUNTS) {
      const field = grid.fields.find((f) => f.id === id)
      if (!field || next[id] !== null || read.layout?.uses.includes(id)) continue
      if (!isVisible(grid, field, next, year) || !isRequired(grid, field, next, year)) continue
      const key = `count:${read.id}:${id}`
      const answer = given.get(key)
      const value = answer ? answer.value : '1'
      asks.set(key, {
        key,
        kind: 'count',
        text: field.label ?? id,
        value,
        sure: false,
        guessed: true,
      })
      if (value !== null) next = { ...next, [id]: Number(value) }
    }
    return next
  }

  /** Says where an entry comes from, for whoever approves it. */
  function remarked(read: Read, grid: FormConfig, values: Values, rows: number): Values {
    const field = grid.fields.find((f) => f.type === 'text' && /^remarks?$/.test(f.id))
    const table = tableOf(read)
    if (!field || !table || asText(values[field.id] ?? '').trim()) return values
    const from = { file: table.file.file.name, sheet: table.sheet.name, rows }
    return { ...values, [field.id]: deps.labels.remark(from) }
  }

  function settle(read: Read) {
    const made = remake(read).finally(() => settling.delete(made))
    settling.add(made)
  }

  async function remake(read: Read) {
    const table = tableOf(read)
    if (!table || phase !== 'check') return
    const run = ++read.run
    const { attempt } = read
    const stale = () => dead || read.run !== run || read.attempt !== attempt || phase !== 'check'
    await recalled
    if (stale()) return
    const base = baseFor(read, table)
    if ('why' in base) {
      leaveOut(read, base)
      return
    }
    read.base = base
    if (!base.found.entries.length) {
      leaveOut(read, { why: 'noEntries' })
      return
    }
    try {
      const forYears = await gridsFor(read, base)
      if (stale()) return
      if (!forYears.size) {
        leaveOut(read, { why: 'noYear' })
        return
      }
      read.grids = forYears
      let made = await make(read, base)
      for (let n = 0; n < 5 && isBehind(read, made); n++) made = await make(read, base)
      if (stale()) return
      const many = tooMany(read, made.words)
      if (many) {
        leaveOut(read, many)
        return
      }
      const asking = unasked(read, made.words).length > 0
      show(read, made, asking ? 'names' : 'ready')
      if (!asking) return
      await askNames(read, base, stale)
      if (stale()) return
      made = await make(read, base)
      for (let n = 0; n < 5 && isBehind(read, made); n++) made = await make(read, base)
      if (!stale()) show(read, made, 'ready')
    } catch {
      if (!stale()) leaveOut(read, { why: 'formFailed' })
    }
  }

  /** Another read may have asked about the same word while these entries were made. */
  const isBehind = (read: Read, made: Made) =>
    made.words.some((word) => word.value === null && resolve(read.code, word)?.value)

  function show(read: Read, made: Made, state: Read['state']) {
    read.why = null
    read.made = made
    read.state = state
    read.summed = summedUp(read, rowsOf(read))
    publish()
  }

  function tooMany(read: Read, words: readonly Word[]): Why | null {
    const names = new Map<string, Set<string>>()
    for (const word of words) {
      const { id, label } = word.field
      const known = names.get(id) ?? new Set()
      names.set(id, known.add(baseOf(read.code, word)))
      if (known.size > MAX_NAMES) {
        return { why: 'tooManyNames', field: label || id, count: known.size }
      }
    }
    return null
  }

  // The names

  /** The words nobody has been asked about, each once whatever year it stands in. */
  function unasked(read: Read, words: readonly Word[]): Word[] {
    if (read.namesFailed) return []
    const open = new Map<string, Word>()
    for (const word of words) {
      if (word.value !== null || word.field.id === SITE || !word.options.length) continue
      // Nobody can guess these: the unit is the customer's to say, the country is the site's.
      if (!word.text && (isUnitField(word.field.id) || asksCountry(word.field))) continue
      if (resolve(read.code, word)) continue
      const base = baseOf(read.code, word)
      const known = open.get(base)
      if (!known || known.rows.size < word.rows.size) open.set(base, word)
    }
    return [...open.values()]
  }

  function hear(read: Read, key: string, choice: Choice) {
    const word = read.seen.get(key)
    if (!word) return
    const option = word.options.find((o) => asText(o.value) === choice.value)
    const heard = { ...choice, ...(option ? { label: optionName(option) } : {}) }
    guesses.set(ownOf(read.code, word), heard)
    const base = baseOf(read.code, word)
    if (choice.value !== null && !guesses.has(base)) guesses.set(base, heard)
  }

  /** One read of an entry type after the other: the next one may hold the same words. */
  async function askNames(read: Read, base: Base, stale: () => boolean) {
    const table = tableOf(read)
    const task = (queues.get(read.code) ?? Promise.resolve()).then(async () => {
      if (stale()) return
      const wordsWith: Suggest[0] = (known) => {
        known.forEach((choice, key) => hear(read, key, choice))
        return unasked(read, build(read, base).words)
      }
      const { choices, failed } = await suggest(
        wordsWith,
        new Map(),
        (data) => gate(() => deps.words(data)),
        [table?.file.file.name, table?.sheet.name, read.name].filter(Boolean).join(', '),
      )
      choices.forEach((choice, key) => hear(read, key, choice))
      // What it left aside stays with the person.
      for (const word of unasked(read, build(read, base).words)) {
        if (!failed) hear(read, word.key, { value: null, sure: false })
      }
      read.namesFailed = failed
    })
    queues.set(
      read.code,
      task.catch(() => undefined),
    )
    await task
  }

  // What the rows come to

  function mainAmount(read: Read, rows: YearRows): FormField | undefined {
    const fields = read.fields.filter((f) => f.type === 'number')
    const uses = read.amounts.map((c) => read.layout?.uses[c])
    const has = (id: string) => rowsHold(rows, id)
    const asked = fields.find((f) => uses.includes(f.id) || f.id === read.layout?.monthAmountsFill)
    // The unit decides which of the two holds a distance, whichever the sheet's column fills.
    const twin = { consumption: 'travel', travel: 'consumption' }[asked?.id ?? '']
    if (asked && twin && !has(asked.id) && has(twin)) {
      return fields.find((f) => f.id === twin) ?? { ...asked, id: twin }
    }
    return asked ?? fields.find((f) => read.layout?.uses.includes(f.id)) ?? fields.at(0)
  }

  function summedUp(read: Read, rows: YearRows): Summed {
    const main = mainAmount(read, rows)
    const all = [...rows].flatMap(([year, list]) => list.map((row) => ({ year, row })))
    const numbers = read.fields.filter((f) => f.type === 'number').map((f) => f.id)
    const add = (into: Map<string, number>, key: string, amount: number) =>
      into.set(key, (into.get(key) ?? 0) + amount)
    const addIn = (
      into: Map<string, Map<string, number>>,
      part: string,
      unit: string,
      amount: number,
    ) => {
      const of = into.get(part) ?? new Map<string, number>()
      into.set(part, of)
      add(of, unit, amount)
    }
    const labelIn = (id: string, values: Values, year: number) => {
      const grid = read.grids.get(year)
      const field = grid?.fields.find((f) => f.id === id)
      const value = asText(values[id] ?? '')
      if (!grid || field?.type !== 'select' || !value) return value
      const option = cellOptions(grid, field, values, year).find((o) => asText(o.value) === value)
      return option ? option.label : value
    }
    const unitOf = (values: Values, year: number) =>
      main && ['consumption', 'travel'].includes(main.id)
        ? labelIn('unit', values, year)
        : (unitNamed([main?.label ?? '']) ?? (main?.label ?? '').toLowerCase())

    const totals = new Map<string, number>()
    const byMonth = new Map<string, number>()
    const months = new Map<string, Map<string, number>>()
    const items = new Map<string, Map<string, number>>()
    const units = new Set<string>()
    const item = itemField(read, rows)
    let issues = 0
    for (const { year, row } of all) {
      const { values } = row
      if (hasIssue(read, year, row)) issues++
      const amount = values[main?.id ?? '']
      const known = typeof amount === 'number' ? amount : Number(amount ?? NaN)
      if (Number.isNaN(known) || amount === '') continue
      const unit = unitOf(values, year)
      add(totals, unit, known)
      const when = `${rowYear(values, year)}-${asText(values.month ?? '').padStart(2, '0')}`
      addIn(months, when, unit, known)
      if (item) addIn(items, labelIn(item, values, year), unit, known)
      // A row of nothing makes this no other list than its copy without the row.
      if (known) units.add(labelIn('unit', values, year))
      // What the emissions follow: an amount, or two multiplied.
      const quantity = numbers
        .map((id) => values[id])
        .filter((n): n is number => typeof n === 'number')
        .reduce((product, n) => product * n, 1)
      add(byMonth, when, quantity)
    }
    const listed = (of: ReadonlyMap<string, number>): Amount[] => {
      const all = [...of].map(([unit, total]) => ({ unit, total }))
      const some = all.filter(({ total }) => total)
      return some.length ? some : all
    }
    const parts: Part[] =
      items.size > 1
        ? [...items]
            .map(([label, of]) => ({ label, totals: listed(of) }))
            .sort((a, b) => b.totals[0].total - a.totals[0].total)
        : [...months]
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([when, of]) => {
              const [year, month] = when.split('-').map(Number)
              return { year, month, totals: listed(of) }
            })
    return {
      entries: all.length,
      issues,
      totals: listed(totals),
      parts: parts.slice(0, MAX_PARTS),
      moreParts: Math.max(0, parts.length - MAX_PARTS),
      unit: [...units].sort().join(','),
      byMonth,
    }
  }

  /** The first list whose answers tell the rows apart: the fuel, the material, the vehicle. */
  function itemField(read: Read, rows: YearRows): string | undefined {
    const lists = read.fields.filter(
      (f) => f.type === 'select' && !isUnitField(f.id) && f.id !== 'source',
    )
    return lists.find((f) => {
      const values = new Set([...rows.values()].flat().map((row) => row.values[f.id]))
      return values.size > 1
    })?.id
  }

  // What the person does

  function answer(key: string, value: string | null) {
    if (phase !== 'check') return
    const option = [...store.getState().questions, ...store.getState().matched]
      .find((q) => q.key === key)
      ?.options?.find((o) => asText(o.value) === value)
    given.set(key, { value, ...(option ? { label: optionName(option) } : {}) })
    for (const table of tables) {
      for (const read of table.reads) {
        // One that waits for the others of its sheet looks the answers up when its turn comes.
        if (read.own || !read.layout || (read.state === 'matching' && !read.base)) continue
        // Its columns are still to be read: "try again" stays.
        if (read.why?.why === 'columnsFailed') continue
        const touched =
          key === `year:${table.file.id}` ||
          key === `trips:${read.id}` ||
          read.base?.asks.some((ask) => ask.key === key) ||
          read.made?.asks.some((ask) => ask.key === key) ||
          read.made?.words.some((word) =>
            [ownOf(read.code, word), baseOf(read.code, word)].includes(key),
          )
        if (touched) settle(read)
      }
    }
    publish()
  }

  function tick(id: string, on: boolean) {
    const read = readBy(id)
    if (!read || phase !== 'check') return
    read.tick = on
    publish()
  }

  function setQuestion(id: string, code: string, methodology = '') {
    const read = readBy(id)
    if (!read || phase !== 'check') return
    read.code = code
    read.methodology = methodology
    read.tick = null
    void match(read)
  }

  function setLayout(id: string, layout: Layout) {
    const read = readBy(id)
    const table = read && tableOf(read)
    if (!table || phase !== 'check') return
    // The person's own columns: the names in them are asked about anew.
    Object.assign(read, { layout, seen: new Map(), own: null, why: null, state: 'names' })
    read.tick = null
    settleTable(table)
    publish()
  }

  /** Has a sheet read that was left out; the person says what it is about. */
  function readAnyway(tableId: string): string | null {
    const table = tables.find((t) => t.id === tableId)
    if (!table || phase !== 'check') return null
    table.out = null
    table.state = 'read'
    const read = table.reads.at(0) ?? newRead(table, '', '')
    if (!read.code) leaveOut(read, { why: 'question' })
    return read.id
  }

  function retry(id: string) {
    const table = tables.find((t) => t.id === id)
    if (table) {
      if (phase === 'check') {
        void readTable(table)
        publish()
      }
      return
    }
    const read = readBy(id)
    if (!read || phase !== 'check') return
    if (read.why?.why === 'trips') {
      // Taken as one trip a row after all: the question comes back.
      given.delete(`trips:${read.id}`)
      settle(read)
    } else if (read.namesFailed) {
      read.namesFailed = false
      settle(read)
    } else void match(read)
  }

  /** The person had the guesses shown that the list first keeps back. */
  const seeAll = () => {
    sawAll = true
  }

  const checkAgain = () => {
    held.forEach((months, key) => {
      if (months === 'failed') held.delete(key)
    })
    publish()
  }

  function setRows(id: string, change: (rows: YearRows) => YearRows) {
    const read = readBy(id)
    if (!read || phase === 'adding') return
    read.own = change(rowsOf(read))
    read.summed = summedUp(read, read.own)
    if (phase === 'rest' && !reads().some((r) => r.own?.size && hasRows(r.own))) phase = 'done'
    publish()
  }

  function undoRows(id: string) {
    const read = readBy(id)
    if (!read || phase !== 'check') return
    read.own = null
    settle(read)
  }

  // Adding

  const has = (months: ReadonlySet<string>, { values }: GridRow) => months.has(monthKey(values))

  /** A read's rows without those for months that hold entries, when the person leaves them out. */
  function toAdd(read: Read): YearRows {
    if (phase !== 'check' || given.get('filled:')?.value !== 'leave') return rowsOf(read)
    return new Map(
      [...rowsOf(read)].map(([year, list]) => {
        const months = held.get(formKey(read.code, year))
        return [year, months instanceof Set ? list.filter((row) => !has(months, row)) : list]
      }),
    )
  }

  async function add(): Promise<Added> {
    const result: Added = { added: 0, refused: 0 }
    while (settling.size) await Promise.all(settling)
    const state = store.getState()
    if (phase === 'adding' || phase === 'done') return result
    if (state.reading || state.checking || state.checkFailed) return result
    if (state.open.length || !state.ready) return result
    const taking = new Set(state.groups.filter((g) => g.ticked).map((g) => g.id))
    const answers = phase === 'check' ? toRemember(taking, state.questions) : []
    // From here on nothing is made anew: a row that was sent must not come a second time.
    const chosen = reads().filter((read) => taking.has(read.id))
    const kept = chosen.map((read) => [read, toAdd(read)] as const)
    phase = 'adding'
    for (const [read, rows] of kept) read.own = rows
    for (const read of reads()) {
      if (!taking.has(read.id)) read.own = null
    }
    const batches = chosen.flatMap((read) =>
      [...rowsOf(read)].flatMap(([year, list]) => {
        const grid = read.grids.get(year)
        const good = list.filter(
          (row) =>
            row.sentIn ||
            (!row.serverError && grid && !faults(grid, row.values, year, false).length),
        )
        return batchesOf(good, read.code).map((batch) => ({ read, batch }))
      }),
    )
    saving = { done: 0, count: batches.reduce((sum, { batch }) => sum + batch.rows.length, 0) }
    publish()
    for (const { read, batch } of batches) {
      const outcome = await send(batch, read.code, read.methodology || undefined)
      if (dead) return result
      const sent = new Set(batch.rows.map((row) => row.id))
      const change = (next: (row: GridRow) => GridRow[]) => {
        read.own = new Map(
          [...rowsOf(read)].map(([year, list]) => [
            year,
            list.flatMap((row) => (sent.has(row.id) ? next(row) : [row])),
          ]),
        )
        read.summed = summedUp(read, read.own)
      }
      if (outcome.kind === 'saved') {
        if (!result.added) rememberAll(answers)
        result.added += batch.rows.length
        change(() => [])
        saving = { ...saving, done: result.added }
      } else if (outcome.kind === 'refused') {
        result.refused += batch.rows.length
        change((row) => [{ ...row, sentIn: undefined, serverError: outcome.messages.get(row.id) }])
      } else {
        const { error, unsure } = outcome
        if (unsure) change((row) => [{ ...row, sentIn: batch.importId }])
        result.stopped = { error, unsure }
        // A batch the server fails on does not hold up the others.
        if (!failedThere(error)) break
      }
      publish()
    }
    saving = null
    phase = chosen.some((read) => hasRows(rowsOf(read))) ? 'rest' : 'done'
    publish()
    return result
  }

  /** What the person saw and let stand, for the next file. Not a blank, which another sheet leaves
   * for another reason, and not "leave out", which would hide rows nobody has looked at. */
  function toRemember(taking: ReadonlySet<string>, questions: readonly Question[]): SheetAnswer[] {
    const out = new Map<string, SheetAnswer>()
    const asked = new Set(questions.map((q) => q.key))
    const seen = new Set(
      (sawAll ? questions : questions.slice(0, shownFirst(questions))).map((q) => q.key),
    )
    for (const read of reads()) {
      if (!taking.has(read.id)) continue
      for (const word of read.made?.words ?? []) {
        const { field, value } = word
        const text = plain(word.text)
        if (!text || value === null || value === LEAVE_OUT) continue
        // In changed rows a guess may have been put right.
        if (!answered(read.code, word)) {
          const own = ownOf(read.code, word)
          const isSeen = seen.has(asked.has(own) ? own : baseOf(read.code, word))
          if (word.sure || read.own || !isSeen) continue
        }
        // One that is too long would have all of them refused.
        if (text.length > MAX_TEXT || value.length > MAX_VALUE) continue
        const question = field.id === SITE ? '' : read.code
        const key = baseOf(read.code, word)
        if (!out.has(key)) out.set(key, { question, field: field.id, text, value })
      }
    }
    return [...out.values()]
  }

  function rememberAll(answers: readonly SheetAnswer[]) {
    for (let n = 0; n < answers.length; n += MAX_ANSWERS) {
      // The entries are added; the next file only asks once more.
      deps.remember(answers.slice(n, n + MAX_ANSWERS)).catch(() => undefined)
    }
  }

  // What the screen shows

  const settled = (read: Read, word: Word) =>
    word.value !== null || word.field.id === SITE || resolve(read.code, word) !== undefined

  function wordQuestions(taken: readonly Read[]): Question[] {
    const all = taken
      .flatMap((read) =>
        (read.made?.words ?? [])
          // One that Claude is still asked about is no question yet.
          .filter((word) => read.state === 'ready' || settled(read, word))
          .map((word) => {
            const own = answered(read.code, word)
            return { code: read.code, word: own ? { ...word, value: own.value } : word }
          }),
      )
      .sort((a, b) => b.word.rows.size - a.word.rows.size)
    const out = new Map<string, Question & { under: Set<string>; in: Set<number> }>()
    const said = ({ value, options }: Pick<Question, 'value'> & { options?: Option[] }) => {
      const option = options?.find((o) => asText(o.value) === value)
      return option ? plain(optionName(option)) : value
    }
    for (const { code, word } of all) {
      const base = baseOf(code, word)
      const first = out.get(base)
      const key = first && said(first) !== said(word) ? ownOf(code, word) : base
      const known = out.get(key)
      if (known) {
        known.rows += word.rows.size
        known.under.add(word.of)
        word.years.forEach((year) => known.in.add(year))
        continue
      }
      const alone = answered(code, word) ? unaided(code, word) : word
      out.set(key, {
        key,
        kind: 'word',
        text: word.text,
        value: word.value,
        sure: alone?.sure ?? false,
        isPersons: !alone?.value,
        rows: word.rows.size,
        ...(word.field.id === SITE ? {} : { code }),
        field: word.field.label || word.field.id,
        options: word.options.map((o) => ({ value: asText(o.value), label: optionName(o) })),
        ...(word.from ? { from: word.from } : {}),
        under: new Set([word.of]),
        in: new Set(word.years),
      })
    }
    return [...out.values()].map(({ under, in: years, ...question }) => ({
      ...question,
      ...(under.size === 1 ? { of: [...under][0] } : {}),
      ...(question.key.startsWith('[') ? {} : { years: [...years].sort().join(', ') }),
    }))
  }

  function askedQuestions(taken: readonly Read[]): Question[] {
    const out = new Map<string, Question>()
    for (const read of taken) {
      for (const { guessed, ...ask } of read.made?.asks ?? []) {
        const rows = read.made?.fileRows ?? 0
        const known = out.get(ask.key)
        if (known) {
          known.rows += rows
          known.sure &&= ask.sure
          known.isPersons ||= !guessed
        } else {
          const answer = given.get(ask.key)
          const value = answer ? answer.value : ask.value
          out.set(ask.key, { ...ask, value, rows, isPersons: !guessed })
        }
      }
    }
    return [...out.values()]
  }

  /** The rows for site months that already hold entries. */
  function doubled(taken: readonly Read[]) {
    let [rows, good, checking, failed] = [0, 0, false, false]
    if (phase !== 'check') return { rows, good, checking, failed }
    for (const read of taken) {
      for (const [year, list] of rowsOf(read)) {
        if (!list.length) continue
        const key = formKey(read.code, year)
        const months = held.get(key)
        if (months === undefined) {
          held.set(key, 'asked')
          deps
            .filled(read.code, year)
            .then(
              (items) =>
                new Set(items.map((item) => monthKey({ [SITE]: item.siteId, month: item.month }))),
            )
            .catch(() => 'failed' as const)
            .then((found) => {
              held.set(key, found)
              if (!dead) publish()
            })
            .catch(() => undefined)
        }
        if (months === 'failed') failed = true
        else if (months === undefined || months === 'asked') checking = true
        else {
          const there = list.filter((row) => has(months, row))
          rows += there.length
          good += there.filter((row) => !hasIssue(read, year, row)).length
        }
      }
    }
    return { rows, good, checking, failed }
  }

  function sameRowsAs(read: Read): Read | undefined {
    const about = read.made?.about
    if (!about?.size || read.own) return undefined
    const before = tableOf(read)?.reads ?? []
    return before.slice(0, before.indexOf(read)).find((other) => {
      const theirs = other.code === read.code ? other.made?.about : undefined
      return theirs && [...about].filter((key) => theirs.has(key)).length * 2 >= about.size
    })
  }

  const nameOf = (read: Read) => {
    const table = tableOf(read)
    return [table?.file.file.name, table?.sheet.name, read.name].filter(Boolean).join(', ')
  }

  /** Looked up once for as long as the columns stay: a file can hold many cells. */
  function unusedIn(table: Table, layouts: Layout[]): string[] {
    const before = table.unused
    if (before?.of.length === layouts.length && layouts.every((l, n) => l === before.of[n])) {
      return before.headings
    }
    const headings = unusedColumns(table.sheet, layouts).map(({ heading }) => heading)
    table.unused = { of: layouts, headings }
    return headings
  }

  function leftRows(): OutRows[] {
    return tables.flatMap((table) => {
      const from = table.reads.filter((read) => read.base)
      if (!from.length) return []
      const rows: OutRows['rows'] = {}
      const put = (why: RowReason, lists: readonly (readonly number[])[]) => {
        const all = [...new Set(lists.flat())].sort((a, b) => a - b)
        if (all.length) rows[why] = all
      }
      const bases = from.flatMap((read) => read.base?.found ?? [])
      const made = from.flatMap((read) => read.made ?? [])
      put(
        'totals',
        bases.map((found) => found.totals),
      )
      put(
        'hidden',
        bases.map((found) => found.hidden),
      )
      // Empty for one fuel is not empty for the next, unless the row is none of the next one's.
      const withAmount = from.flatMap((read) => {
        const empty = new Set(read.base?.found.empty)
        return read.sheet.rows.flatMap(({ number }) => (empty.has(number) ? [] : [number]))
      })
      put('empty', [
        bases.flatMap((found) => found.empty).filter((row) => !withAmount.includes(row)),
      ])
      put(
        'formless',
        made.map((m) => m.formless),
      )
      put(
        'skipped',
        made.map((m) => m.skipped),
      )
      put(
        'tooFar',
        made.map((m) => m.tooFar),
      )
      put('other', [table.unread])
      const layouts = table.reads.flatMap((read) => read.layout ?? [])
      const columns = unusedIn(table, layouts)
      if (!Object.keys(rows).length && !columns.length) return []
      return [{ key: table.id, file: table.file.file.name, sheet: table.sheet.name, rows, columns }]
    })
  }

  function publish() {
    if (dead) return
    const checking = phase === 'check'
    const shown = reads().filter((read) =>
      checking ? read.made && read.state !== 'out' : read.own && hasRows(read.own),
    )
    const whole = checking ? shown.filter((read) => read.summed) : []
    const repeats = repeatsOf(
      whole.map((read): ReadTotals => ({
        id: read.id,
        code: read.code,
        unit: read.summed?.unit ?? '',
        byMonth: read.summed?.byMonth ?? new Map(),
      })),
    )
    const groups = shown.map((read): Group => {
      const table = tableOf(read)
      const repeated = repeats.get(read.id)
      const other = repeated ? readBy(repeated) : undefined
      const same = checking ? sameRowsAs(read) : undefined
      return {
        id: read.id,
        file: table?.file.file.name ?? '',
        sheet: table?.sheet.name ?? '',
        ...(table?.fromRow === undefined ? {} : { fromRow: table.fromRow }),
        name: read.name,
        code: read.code,
        methodology: read.methodology,
        matching: read.state === 'names',
        namesFailed: read.namesFailed,
        ticked: !checking || (read.tick ?? (repeated === undefined && !same)),
        ...(repeated === undefined ? {} : { repeats: other ? nameOf(other) : '' }),
        ...(same ? { sameRows: nameOf(same) } : {}),
        rows: read.made?.fileRows ?? 0,
        fromAbove: read.base?.found.filled ?? 0,
        entries: read.summed?.entries ?? 0,
        issues: read.summed?.issues ?? 0,
        totals: read.summed?.totals ?? [],
        parts: read.summed?.parts ?? [],
        moreParts: read.summed?.moreParts ?? 0,
        edited: checking && read.own !== null,
      }
    })
    const ticked = new Set(groups.filter((group) => group.ticked).map((group) => group.id))
    const taken = shown.filter((read) => ticked.has(read.id))
    const asking = checking ? taken.filter((read) => !read.own) : []
    const double = doubled(taken)
    const all = [...askedQuestions(asking), ...wordQuestions(asking)]
    if (double.rows) {
      const value = given.get('filled:')?.value ?? null
      all.push({
        key: 'filled:',
        kind: 'filled',
        text: '',
        value,
        sure: false,
        rows: double.rows,
        isPersons: true,
      })
    }
    const questions = all
      .filter((q) => !q.sure)
      .sort((a, b) => Number(b.isPersons) - Number(a.isPersons))
    const matched = all.filter((q) => q.sure)
    const issues = groups.reduce((sum, g) => sum + (g.ticked ? g.issues : 0), 0)
    const leaving = given.get('filled:')?.value === 'leave' ? double.good : 0
    const count = taken.reduce(
      (sum, read) => sum + (read.summed ? read.summed.entries - read.summed.issues : 0),
      0,
    )
    const unread = tables.filter(
      (table) =>
        table.state === 'reading' ||
        table.reads.some((read) => read.state === 'matching' || read.state === 'names'),
    ).length
    const opening = files.some((file) => file.opening)
    store.setState({
      files: files.map(({ id, file, fault }) => ({ id, name: file.name, fault })),
      reading:
        checking && (opening || unread)
          ? { done: tables.length - unread, count: opening ? 0 : tables.length }
          : null,
      rows: groups.reduce((sum, group) => sum + group.rows, 0),
      questions,
      matched,
      open: all.filter((q) => q.value === null).map((q) => q.key),
      groups,
      outSheets: checking
        ? tables.flatMap((table) => {
            const { id, file, sheet, fromRow, out } = table
            const about = {
              file: file.file.name,
              sheet: sheet.name,
              ...(fromRow === undefined ? {} : { fromRow }),
              tableId: id,
            }
            return [
              ...(out ? [{ ...about, key: id, name: '', why: out }] : []),
              ...table.reads.flatMap((read) =>
                read.state === 'out' && read.why
                  ? [{ ...about, key: read.id, name: read.name, why: read.why, readId: read.id }]
                  : [],
              ),
            ]
          })
        : [],
      outRows: checking ? leftRows() : [],
      details: new Map(
        reads().map((read): [string, ReadDetail] => {
          const table = tableOf(read)
          return [
            read.id,
            {
              id: read.id,
              file: table?.file.file.name ?? '',
              sheetName: table?.sheet.name ?? '',
              sheet: read.sheet,
              layout: read.layout,
              fields: read.fields,
              code: read.code,
              methodology: read.methodology,
              formYear: read.formYear,
              loading: read.state === 'matching',
              why: read.why,
              grids: read.grids,
              rows: rowsOf(read),
              filled: new Map(
                [...read.grids.keys()].flatMap((year) => {
                  const months = held.get(formKey(read.code, year))
                  return months instanceof Set ? [[year, months] as const] : []
                }),
              ),
              edited: read.own !== null,
            },
          ]
        }),
      ),
      ready: count - leaving,
      issues,
      checking: double.checking,
      checkFailed: double.failed,
      phase,
      saving,
    })
  }

  return {
    store,
    addFiles,
    answer,
    seeAll,
    tick,
    setQuestion,
    setLayout,
    readAnyway,
    retry,
    checkAgain,
    setRows,
    undoRows,
    add,
    /** While the window shows it. Once left, whatever still comes in is of no use. */
    live: (on: boolean) => {
      dead = !on
    },
  }
}

/** Guesses on show before the rest is asked for; what only a person can answer always shows. */
export const shownFirst = (questions: readonly Question[]) =>
  Math.max(12, questions.filter((question) => question.isPersons).length)

/** Whether rows of one column belong to different entry types. */
const isMixed = (reads: SheetReads['reads']) =>
  reads.some((read, n) =>
    reads
      .slice(0, n)
      .some(
        (other) =>
          (other.questionCode !== read.questionCode || other.methodology !== read.methodology) &&
          other.columns.some((c) => read.columns.includes(c)),
      ),
  )

const hasRows = (rows: YearRows) => [...rows.values()].some((list) => list.length > 0)

const rowsHold = (rows: YearRows, id: string) =>
  [...rows.values()].some((list) =>
    list.some(({ values }) => values[id] !== null && values[id] !== undefined),
  )

/** A list of flights needs no number: the airports give the distance. */
const namesAirports = ({ rows, width }: Sheet) =>
  Array.from({ length: width }, (_, c) => {
    const texts = rows.flatMap((row) => row.cells.at(c)?.text.trim() || [])
    return (
      texts.filter((text) => /^[A-Z]{3}$/.test(text)).length * 2 >= texts.length && texts.length > 0
    )
  }).filter(Boolean).length > 1

const failedThere = (error: unknown) =>
  typeof error === 'object' && error !== null && 'status' in error && Number(error.status) >= 500
