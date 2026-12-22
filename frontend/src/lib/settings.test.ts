import { describe, expect, it } from 'vitest'

import { sectionsFor } from './settings'

describe('sectionsFor', () => {
  it('gives the org admin every section', () => {
    expect(sectionsFor('org_admin')).toEqual([
      'profile',
      'organization',
      'operational-data',
      'sites-users',
      'activity-logs',
    ])
  })

  it('keeps operational data from owners, and the activity log from managers too', () => {
    expect(sectionsFor('owner')).toEqual([
      'profile',
      'organization',
      'sites-users',
      'activity-logs',
    ])
    expect(sectionsFor('manager')).toEqual(['profile', 'organization', 'sites-users'])
  })
})
