import { describe, expect, it } from 'vitest'

import { mailFailed } from './mail'

describe('mailFailed', () => {
  it('is true only when the result says the mail was not sent', () => {
    expect(mailFailed({ result: { id: 'a', mailSent: false } })).toBe(true)
    expect(mailFailed({ result: { id: 'a', mailSent: true } })).toBe(false)
  })

  it('is false for a held change, a dry run or a reply without a mail result', () => {
    expect(mailFailed({ changeRequestId: 'c', detail: 'Held' })).toBe(false)
    expect(mailFailed({ result: { id: null, mailSent: null } })).toBe(false)
    expect(mailFailed({ result: { ok: true } })).toBe(false)
    expect(mailFailed(undefined)).toBe(false)
  })
})
