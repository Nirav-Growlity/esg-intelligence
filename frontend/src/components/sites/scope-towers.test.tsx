import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ScopeTowers } from './scope-towers'

const COLOR = '#d97706'

/** Floors drawn in the scope's colour and floors still open, from a lone tower's front faces. */
function floors(answered: number, total: number) {
  const { container } = render(
    <ScopeTowers towers={[{ key: '1', label: 'Scope 1', color: COLOR, answered, total }]} />,
  )
  const paths = [...container.querySelectorAll('path')].map((path) => path.getAttribute('d') ?? '')
  const count = (d = '') => d.split('M').length - 1
  return { built: count(paths[1]), open: count(paths[4]) }
}

describe('ScopeTowers', () => {
  it('builds a floor per answered question', () => {
    expect(floors(2, 13)).toEqual({ built: 2, open: 11 })
    expect(floors(0, 3)).toEqual({ built: 0, open: 3 })
    expect(floors(3, 3)).toEqual({ built: 3, open: 0 })
  })

  it('never builds past the top', () => {
    expect(floors(5, 3)).toEqual({ built: 3, open: 0 })
  })

  it('stands as one empty block when a scope has no questions', () => {
    expect(floors(0, 0)).toEqual({ built: 0, open: 1 })
  })
})
