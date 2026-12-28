import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { FilterOptions } from '@/api/generated/model'
import type { AuditSearch } from '@/lib/audit'
import { messagesFor } from '@/lib/messages'

import { useChips } from './chips'
import { StaffFilters } from './staff-filters'

vi.mock('./export-menu', () => ({ ExportMenu: () => <button type="button">Export</button> }))

const OPTIONS = {
  organizations: [
    { id: 'org-1', name: 'Kestrel Aerostructures' },
    { id: 'org-2', name: 'Tallgrass Dairy' },
  ],
  actors: [{ id: 'u-1', name: 'Greta Prakash' }],
  modules: [{ value: 'sites', count: 3 }],
  actions: [
    { value: 'update', count: 4 },
    { value: 'delete', count: 1 },
  ],
  sites: [],
  questions: [],
} as unknown as FilterOptions

type Props = Partial<Pick<Parameters<typeof StaffFilters>[0], 'variant' | 'orgId'>>

function Filters({
  search,
  onChange,
  ...props
}: Props & { search: AuditSearch; onChange: (next: AuditSearch) => void }) {
  const chips = useChips(search, OPTIONS)
  return (
    <StaffFilters
      variant="growlity"
      {...props}
      search={search}
      options={OPTIONS}
      chips={chips}
      onChange={onChange}
    />
  )
}

function show(search: AuditSearch = {}, props: Props = {}) {
  const onChange = vi.fn()
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <Filters search={search} onChange={onChange} {...props} />
    </IntlProvider>,
  )
  return onChange
}

async function menu() {
  fireEvent.click(screen.getByRole('button', { name: 'Add filter' }))
  return within(await screen.findByRole('dialog'))
}

afterEach(cleanup)

describe('StaffFilters', () => {
  it('narrows by a value picked in two steps and starts at page 1', async () => {
    const onChange = show({ module: ['sites'], page: 4 })
    const popup = await menu()
    fireEvent.click(popup.getByRole('button', { name: 'Organization' }))
    fireEvent.click(popup.getByRole('button', { name: 'Tallgrass Dairy' }))
    expect(onChange).toHaveBeenCalledWith({ module: ['sites'], orgId: 'org-2' })
  })

  it('offers people only within one organization, and other organizations only outside it', async () => {
    show()
    const popup = await menu()
    expect(popup.queryByRole('button', { name: 'Person' })).toBeNull()
    cleanup()

    show({}, { orgId: 'org-1' })
    const history = await menu()
    expect(history.getByRole('button', { name: 'Person' })).toBeTruthy()
    expect(history.queryByRole('button', { name: 'Organization' })).toBeNull()
  })

  it('filters by a changed field once it is applied', async () => {
    const onChange = show()
    const popup = await menu()
    fireEvent.click(popup.getByRole('button', { name: 'Changed field' }))
    const input = popup.getByRole('textbox', { name: 'Changed field' })
    fireEvent.change(input, { target: { value: ' consumption ' } })
    expect(onChange).not.toHaveBeenCalled()
    fireEvent.click(popup.getByRole('button', { name: 'Apply' }))
    expect(onChange).toHaveBeenCalledWith({ changedField: 'consumption' })
  })

  it('shows what is on as chips that go one by one or together', () => {
    const onChange = show({ orgId: 'org-1', actorId: ['u-1'], q: 'boiler' })
    fireEvent.click(
      screen.getByRole('button', { name: 'Remove Organization Kestrel Aerostructures' }),
    )
    expect(onChange).toHaveBeenLastCalledWith({ q: 'boiler' })
    fireEvent.click(screen.getByRole('button', { name: 'Clear all' }))
    expect(onChange).toHaveBeenLastCalledWith({})
  })

  it('has no export on the admin log', () => {
    show({}, { variant: 'admin' })
    expect(screen.queryByRole('button', { name: 'Export' })).toBeNull()
  })
})
