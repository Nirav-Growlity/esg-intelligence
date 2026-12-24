import { keepPreviousData } from '@tanstack/react-query'
import { useState } from 'react'

import { useOrgsFeatureMatrix } from '@/api/generated/orgs/orgs'
import {
  changedFields,
  featureChanges,
  type OrgField,
  type OrgValues,
  PLANS,
  SCOPE3,
  undoValues,
} from '@/lib/admin/org-edits'
import { type LogoValue, NO_LOGO_CHANGE } from '@/lib/logo'

export type OrgErrors = Partial<Record<OrgField, { message?: string }>>

const without = <T extends object>(from: T, keys: Iterable<string>): T => {
  const gone = new Set(keys)
  return Object.fromEntries(Object.entries(from).filter(([key]) => !gone.has(key))) as T
}

/** What someone changed on an organization and hasn't saved. Only the changes are held, over the
 * saved values, so a refetch never overwrites them and a field typed back is no change. */
export function useOrgDraft(saved: OrgValues, { orgId, features = true }: DraftOptions = {}) {
  const [edits, setEdits] = useState<Partial<OrgValues>>({})
  const [picks, setPicks] = useState<Record<string, string>>({})
  const [logo, setLogo] = useState<LogoValue>(NO_LOGO_CHANGE)
  const [errors, setErrors] = useState<OrgErrors>({})
  const [logoError, setLogoError] = useState<string | null>(null)
  const values: OrgValues = { ...saved, ...edits }

  const matrixOf = ({ subscription, scope3Selection }: OrgValues) => ({
    org: orgId,
    plan: PLANS.find((plan) => plan === subscription) ?? ('' as const),
    scope3: SCOPE3.find((method) => method === scope3Selection) ?? ('' as const),
  })
  const savedMatrix = useOrgsFeatureMatrix(matrixOf(saved), { query: { enabled: features } })
  const matrix = useOrgsFeatureMatrix(matrixOf(values), {
    query: { enabled: features, placeholderData: keepPreviousData },
  })
  const preset = matrix.data?.states ?? {}
  const states: Record<string, string> = { ...preset, ...picks }
  const moved = featureChanges(
    matrix.data?.catalog ?? [],
    savedMatrix.data?.states ?? preset,
    states,
  )

  const fields = changedFields(saved, values)
  const logoChanged = logo.file !== null || logo.remove

  return {
    saved,
    values,
    errors,
    fields,
    logo,
    logoError,
    logoChanged,
    features: {
      catalog: matrix.data?.catalog,
      states,
      /** Each change against the saved access; `own` when picked by hand, not by the plan. */
      changes: moved.map((change) => ({ ...change, own: change.key in picks })),
      editable: values.subscription === 'custom',
      /** Only a custom plan sends its own states, and only once they were read. */
      ready: values.subscription !== 'custom' || (!!matrix.data && !matrix.isPlaceholderData),
      /** The states of another plan are on screen while this one's load. */
      loading: matrix.isPending || matrix.isPlaceholderData,
      failed: matrix.isError,
      retry: () => void matrix.refetch(),
    },
    /** What the person changed; features the new plan brings along are not counted. */
    count: fields.length + (logoChanged ? 1 : 0) + moved.filter(({ key }) => key in picks).length,

    set: (patch: Partial<OrgValues>) => {
      setEdits((now) => ({ ...now, ...patch }))
      setErrors((now) => without(now, Object.keys(patch)))
      // A new preset (plan or Scope 3 method changed) replaces the picks.
      if ('subscription' in patch || 'scope3Selection' in patch) setPicks({})
    },
    pick: (key: string, state: string) =>
      setPicks((now) => (preset[key] === state ? without(now, [key]) : { ...now, [key]: state })),
    pickLogo: (next: LogoValue) => {
      setLogo(next)
      setLogoError(null)
    },
    refuse: (next: OrgErrors, logoProblem?: string) => {
      setErrors(next)
      setLogoError(logoProblem ?? null)
    },
    undo: (field: OrgField) => {
      const back = undoValues(saved, field)
      setEdits((now) => without(now, Object.keys(back)))
      setErrors((now) => without(now, Object.keys(back)))
      if (field === 'subscription' || field === 'scope3Selection') setPicks({})
    },
    undoPick: (key: string) => setPicks((now) => without(now, [key])),
    reset: () => {
      setEdits({})
      setPicks({})
      setLogo(NO_LOGO_CHANGE)
      setErrors({})
      setLogoError(null)
    },
    /** After a save: what was sent is done, what was typed meanwhile stays. */
    settle: () => {
      setEdits((now) =>
        Object.fromEntries(
          Object.entries(now).filter(([key, value]) => value !== values[key as OrgField]),
        ),
      )
      setPicks((now) =>
        Object.fromEntries(Object.entries(now).filter(([key, state]) => state !== picks[key])),
      )
      setLogo((now) => (now === logo ? NO_LOGO_CHANGE : now))
      setErrors({})
      setLogoError(null)
    },
  }
}

interface DraftOptions {
  orgId?: string
  /** Off for staff who may not read feature access. */
  features?: boolean
}

export type OrgDraft = ReturnType<typeof useOrgDraft>
