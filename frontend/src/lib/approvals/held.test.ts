import { badgeText } from './counts'
import { isHeld, savedText } from './held'

describe('held changes (202)', () => {
  const held = {
    dryRun: false,
    pending: true,
    changeRequestId: 'r1',
    detail: 'Sent to Super Admin for approval',
  }

  it('recognises the held body', () => {
    expect(isHeld(held)).toBe(true)
    expect(isHeld({ ...held, changeRequestId: null })).toBe(true)
    expect(isHeld({ dryRun: false, result: { id: 'x' } })).toBe(false)
    expect(isHeld(undefined)).toBe(false)
  })

  it("toasts the server's message for a held change, else the screen's", () => {
    expect(savedText(held, 'Site updated')).toBe('Sent to Super Admin for approval')
    expect(savedText({ dryRun: false, result: {} }, 'Site updated')).toBe('Site updated')
  })
})

describe('badgeText', () => {
  it('hides at 0 and caps at 99+', () => {
    expect(badgeText(0)).toBeNull()
    expect(badgeText(undefined)).toBeNull()
    expect(badgeText(1)).toBe('1')
    expect(badgeText(99)).toBe('99')
    expect(badgeText(100)).toBe('99+')
  })
})
