import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { IntlProvider } from 'use-intl'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { messagesFor } from '@/lib/messages'

import { MultiSearchSelect, SearchSelect } from './search-select'

const OPTIONS = ['Butane', 'Natural gas', 'Propane'].map((label) => ({ value: label, label }))

function show(value: string, clearable = false) {
  const onChange = vi.fn()
  render(
    <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
      <label htmlFor="fuel">Type</label>
      <SearchSelect
        id="fuel"
        value={value}
        onChange={onChange}
        options={OPTIONS}
        placeholder="Select Type"
        emptyText="No options"
        clearable={clearable}
      />
    </IntlProvider>,
  )
  return onChange
}

afterEach(cleanup)

describe('SearchSelect', () => {
  it('shows the choice on a button, not in a text field', () => {
    show('Butane')
    const trigger = screen.getByLabelText('Type')
    expect(trigger.tagName).toBe('BUTTON')
    expect(trigger).toHaveTextContent('Butane')
  })

  it('says what a filter without a visible label chooses, and the choice', () => {
    const filter = (value: string, placeholder: string) => (
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <SearchSelect
          name="Fuel"
          value={value}
          onChange={vi.fn()}
          options={OPTIONS}
          placeholder={placeholder}
          emptyText="No options"
        />
      </IntlProvider>
    )
    const { rerender } = render(filter('Butane', 'All fuels'))
    const trigger = screen.getByRole('combobox')
    expect(trigger).toHaveAccessibleName('Fuel: Butane')
    rerender(filter('', 'All fuels'))
    expect(trigger).toHaveAccessibleName('Fuel: All fuels')
    rerender(filter('', 'Fuel'))
    expect(trigger).toHaveAccessibleName('Fuel')
  })

  it('searches inside the list and picks', () => {
    const onChange = show('')
    expect(screen.getByLabelText('Type')).toHaveTextContent('Select Type')
    fireEvent.click(screen.getByLabelText('Type'))
    expect(screen.getAllByRole('option')).toHaveLength(3)
    fireEvent.change(screen.getByPlaceholderText('Search'), { target: { value: 'nat' } })
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['Natural gas'])
    fireEvent.click(screen.getByRole('option'))
    expect(onChange).toHaveBeenCalledWith('Natural gas')
  })

  it('picks the first match with Enter', () => {
    const onChange = show('')
    fireEvent.click(screen.getByLabelText('Type'))
    const search = screen.getByPlaceholderText('Search')
    // The list only follows real typing, which carries an input type.
    fireEvent.input(search, { target: { value: 'pro' }, inputType: 'insertText' })
    fireEvent.keyDown(search, { key: 'Enter' })
    expect(onChange).toHaveBeenCalledWith('Propane')
  })

  it('clears only where the screen allows it', () => {
    show('Butane')
    expect(screen.queryByRole('button', { name: 'Clear' })).toBeNull()
    cleanup()
    const onChange = show('Butane', true)
    fireEvent.click(screen.getByRole('button', { name: 'Clear' }))
    expect(onChange).toHaveBeenCalledWith('')
  })
})

describe('MultiSearchSelect', () => {
  it('keeps its choices on Escape, which closes what is around it', () => {
    const onChange = vi.fn()
    const onEscape = vi.fn()
    render(
      <IntlProvider locale="en" messages={messagesFor('en')} timeZone="UTC">
        <div onKeyDown={onEscape}>
          <MultiSearchSelect
            aria-label="Sites"
            value={['Butane', 'Propane']}
            onChange={onChange}
            options={OPTIONS}
            emptyText="No options"
          />
        </div>
      </IntlProvider>,
    )
    fireEvent.keyDown(screen.getByLabelText('Sites'), { key: 'Escape' })
    expect(onChange).not.toHaveBeenCalled()
    expect(screen.getByText('Butane')).toBeInTheDocument()
    expect(onEscape).toHaveBeenCalledOnce()
  })
})
