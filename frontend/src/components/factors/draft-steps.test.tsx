import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { IntlProvider } from 'use-intl'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { DraftSummary } from '@/api/generated/model'
import type { FactorStep } from '@/lib/factors'
import { messagesFor } from '@/lib/messages'

import { DraftSteps } from './draft-steps'

const navigate = vi.fn<(to: unknown) => Promise<void>>(() => Promise.resolve())
const approve = vi.fn<(input: unknown) => Promise<object>>(() => Promise.resolve({}))
const publish = vi.fn<(input: unknown) => Promise<object>>(() => Promise.resolve({}))
let draft: DraftSummary | null
let grants: string[]

vi.mock('@tanstack/react-router', () => ({
  Link: ({
    to,
    params,
    children,
    'aria-current': current,
  }: {
    to: string
    params?: Record<string, string>
    children?: ReactNode
    'aria-current'?: 'step'
  }) => (
    <a
      href={to.replace(/\$(\w+)/g, (_, key: string) => params?.[key] ?? '')}
      aria-current={current}
    >
      {children}
    </a>
  ),
  useNavigate: () => navigate,
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@/lib/session', () => ({ useSession: () => ({ staff: { grants } }) }))
vi.mock('@/components/factors/hooks', () => ({
  useRefreshFactors: () => () => Promise.resolve(),
  useFactorText: () => (value: string | null) => value ?? 'N/A',
}))
vi.mock('@/components/factors/import-dialog', () => ({ ImportDialog: () => null }))
vi.mock('@/api/generated/factors/factors', () => {
  const read = (data: unknown) => ({ data, isSuccess: true, isPending: false, error: null })
  const write = (mutateAsync: unknown) => ({ mutateAsync, isPending: false })
  return {
    useFactorsCatalog: () =>
      read({ questions: [{ code: 'Q4', title: 'Imported Electricity' }], years: [2026] }),
    useFactorsSets: () => read({ draft, inEffect: null, fromYear: null, revisions: [] }),
    useFactorsSetRows: () => read({ columns: [], rows: [] }),
    useFactorsSetDiff: () =>
      read({
        changed: [],
        addedContexts: [],
        removedContexts: [],
        addedUnits: [],
        removedUnits: [],
        addedSources: [],
        removedSources: [],
        choicesWithoutFactors: null,
        factorsWithoutChoices: null,
        imports: [],
      }),
    useFactorsEditDraft: () => write(vi.fn()),
    useFactorsDiscard: () => write(vi.fn()),
    useFactorsApprove: () => write(approve),
    useFactorsPublish: () => write(publish),
  }
})

const person = { id: 'p1', name: 'Kwame Asante' }
const DRAFT = {
  id: 'draft-1',
  status: 'draft',
  year: 2026,
  revision: 4,
  baseYear: 2026,
  baseRevision: 3,
  contributors: [person],
  approvedBy: null,
  youWorkedOnIt: false,
} as unknown as DraftSummary

function show(step: FactorStep) {
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <DraftSteps method="defra" code="Q4" asked={2026} step={step} />
    </IntlProvider>,
  )
}

const stepTo = (step: string) => ({
  to: '/admin/emission-factors/$question/$step',
  params: { question: 'Q4', step },
  search: { method: 'defra', year: 2026 },
})

beforeEach(() => {
  draft = DRAFT
  grants = ['emission_factors.view', 'emission_factors.manage', 'emission_factors.approve']
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('DraftSteps', () => {
  it('moves on to publishing once the draft is approved', async () => {
    show('check')
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
    await waitFor(() => expect(navigate).toHaveBeenCalledWith(stepTo('publish')))
    expect(approve).toHaveBeenCalledWith({ data: { draftId: 'draft-1' } })
  })

  it('keeps someone who worked on the draft from approving it, and says why', () => {
    draft = { ...DRAFT, youWorkedOnIt: true }
    show('check')
    const button = screen.getByRole<HTMLButtonElement>('button', { name: 'Approve' })
    expect(button.disabled).toBe(true)
    const reason = document.getElementById(button.getAttribute('aria-describedby') ?? '')
    expect(reason?.textContent).toBe('You worked on this draft')
  })

  it('stays on the check until the draft is approved', () => {
    show('publish')
    expect(screen.queryByRole('button', { name: 'Publish' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Approve' })).toBeTruthy()
    expect(screen.getByText('Check and approve').getAttribute('aria-current')).toBe('step')
  })

  it('publishes after a confirmation and returns to the question', async () => {
    draft = { ...DRAFT, status: 'approved', approvedBy: { id: 'p2', name: 'Ines Calloway' } }
    show('publish')
    fireEvent.click(screen.getByRole('button', { name: 'Publish' }))
    expect(publish).not.toHaveBeenCalled()
    const dialog = await screen.findByRole('alertdialog')
    expect(dialog.textContent).toContain('Publish Q4 2026 revision 4?')
    const buttons = [...dialog.querySelectorAll('button')]
    fireEvent.click(buttons.find((button) => button.textContent === 'Publish') as HTMLElement)
    await waitFor(() =>
      expect(navigate).toHaveBeenCalledWith({
        to: '/admin/emission-factors/$question',
        params: { question: 'Q4' },
        search: { method: 'defra', year: 2026 },
      }),
    )
    expect(publish).toHaveBeenCalledWith({ data: { draftId: 'draft-1' } })
  })

  it('offers no decision to staff who may only look', () => {
    grants = ['emission_factors.view']
    show('check')
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('says so when the draft is gone', () => {
    draft = null
    show('edit')
    expect(screen.getByText('No open draft')).toBeTruthy()
    expect(screen.getByRole('link').getAttribute('href')).toBe('/admin/emission-factors/Q4')
  })
})
