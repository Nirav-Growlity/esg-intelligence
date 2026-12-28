import { type QueryClient, queryOptions, useQuery, useQueryClient } from '@tanstack/react-query'
import { useFormatter } from 'use-intl'

import {
  getGhgEntriesQueryKey,
  getGhgProtocolMetadataQueryKey,
  getGhgQuestionRevisionsQueryKey,
  getGhgScopeQuestionsQueryKey,
  ghgFormConfig,
  ghgProtocolMetadata,
  useGhgEntries,
  useGhgScopeQuestions,
} from '@/api/generated/ghg/ghg'
import { getSitesListQueryKey } from '@/api/generated/sites/sites'

import type { FormConfig, Option } from './form-engine'
import { isProtocol } from './questions'

/** The question's or category's form in force for the year, with its factors, in the
 * engine's shape. `month` and `bulk` change only the India CEA sources of Q4 and Q19. */
export const formConfigQuery = (code: string, year: number, month?: number, bulk = false) =>
  queryOptions({
    queryKey: ['ghg-form', code, year, month ?? null, bulk],
    queryFn: async ({ signal }) => {
      const method = isProtocol(code) ? 'ghgp' : 'defra'
      const out = await ghgFormConfig(method, code, { year, month, bulk }, { signal })
      return {
        ...(out.form as object),
        emissionFactors: out.emissionFactors,
      } as unknown as FormConfig
    },
    staleTime: 5 * 60_000,
  })

export const useFormConfig = (code: string, year: number, month?: number, bulk = false) =>
  useQuery(formConfigQuery(code, year, month, bulk))

export interface EntryPeriod {
  siteId: string
  code: string
  month: number
  year: number
}

/** A category of the GHG Protocol metadata (E12): its form's methodology options. */
export interface ProtocolCategory {
  code: string
  methodologies: Option[]
}

const isOption = (o: unknown): o is Option =>
  typeof o === 'object' && o !== null && typeof (o as Option).value === 'string'

/** The categories with a form for the year and their methodology options (E12). */
export const protocolMetadataQuery = (year: number) =>
  queryOptions({
    queryKey: getGhgProtocolMetadataQueryKey({ year: String(year) }),
    queryFn: async ({ signal }): Promise<ProtocolCategory[]> => {
      const out = await ghgProtocolMetadata({ year: String(year) }, { signal })
      return out.categories.map((c) => ({
        code: c.id,
        methodologies: c.methodologies.filter(isOption),
      }))
    },
    staleTime: 5 * 60_000,
  })

/** A category's methodology options for the year: none when it has no form that year, `null`
 * when the metadata could not be loaded. */
export async function formMethodologies(
  queryClient: QueryClient,
  code: string,
  year: number,
): Promise<Option[] | null> {
  try {
    const categories = await queryClient.query(protocolMetadataQuery(year))
    return categories.find((c) => c.code === code)?.methodologies ?? []
  } catch {
    return null
  }
}

export const useProtocolMetadata = (year: number, enabled = true) =>
  useQuery({ ...protocolMetadataQuery(year), enabled })

/** The scope's questions with their filled markers, and the progress bar's counts (E11). */
export function useScopeQuestions(
  { siteId, scope, month, year }: Omit<EntryPeriod, 'code'> & { scope: string },
  enabled = true,
) {
  return useGhgScopeQuestions(
    { scope, siteId, month: String(month), year: String(year) },
    { query: { enabled } },
  )
}

/** The month's rows; a category's only those of the methodology. */
export function useEntryRows({
  siteId,
  code,
  month,
  year,
  methodology,
}: EntryPeriod & { methodology?: string }) {
  return useGhgEntries({
    siteId,
    questionCode: code,
    month: String(month),
    year: String(year),
    ...(methodology ? { methodology } : {}),
  })
}

/** Everything a write can change: the grid, the menu's markers and progress, the history,
 * the site list's columns. */
export function useRefreshEntries() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all([
      ...[
        getGhgEntriesQueryKey(),
        getGhgScopeQuestionsQueryKey(),
        getGhgQuestionRevisionsQueryKey(),
        getSitesListQueryKey(),
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
      // A row's own history: `/api/v1/ghg/entries/<id>/revisions`.
      queryClient.invalidateQueries({
        predicate: (query) => String(query.queryKey[0]).startsWith(ROW_HISTORY),
      }),
    ])
}

const ROW_HISTORY = '/api/v1/ghg/entries/'

/** Numbers as reports show them: whole numbers without decimals, others with exactly five,
 * in the reader's locale; nothing to show is "-" (number-format.ts). */
export function useReportNumber() {
  const format = useFormatter()
  return (value: unknown): string => {
    if (value === null || value === undefined || (typeof value === 'string' && !value.trim())) {
      return '-'
    }
    const n = Number(value)
    if (!Number.isFinite(n)) return '-'
    const x = Object.is(n, -0) ? 0 : n
    return Number.isInteger(x)
      ? format.number(x, { maximumFractionDigits: 0 })
      : format.number(x, { minimumFractionDigits: 5, maximumFractionDigits: 5 })
  }
}

/** Totals with exactly two decimals (format-amount.tsx), in the reader's locale. */
export function useAmount() {
  const format = useFormatter()
  return (value: number) =>
    format.number(value, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
