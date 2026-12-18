import { LANGUAGES, normalizeLocale, readLocale } from './locale'

describe('normalizeLocale', () => {
  it('takes the first supported value, trimmed and lowercased', () => {
    expect(normalizeLocale(' DE ')).toBe('de')
    expect(normalizeLocale('xx', 'ja')).toBe('ja')
    expect(normalizeLocale(undefined, null, 'zh')).toBe('zh')
    expect(normalizeLocale('de-DE')).toBe('en')
    expect(normalizeLocale()).toBe('en')
  })
})

describe('readLocale', () => {
  it('reads NEXT_LOCALE, then app_locale, then English', () => {
    expect(readLocale('a=1; NEXT_LOCALE=fr; app_locale=de')).toBe('fr')
    expect(readLocale('NEXT_LOCALE=xx; app_locale=de')).toBe('de')
    expect(readLocale('app_locale=PL')).toBe('pl')
    expect(readLocale('')).toBe('en')
  })

  it('skips a cookie whose value is not valid percent-encoding', () => {
    expect(readLocale('NEXT_LOCALE=%E0%A4; app_locale=de')).toBe('de')
    expect(readLocale('NEXT_LOCALE=%zz')).toBe('en')
  })
})

describe('LANGUAGES', () => {
  it('lists the fourteen locales with their English and native names', () => {
    expect(LANGUAGES.map((l) => l.code)).toEqual(
      'en de fr es it nl pt pl sv da fi ja zh hi'.split(' '),
    )
    expect(LANGUAGES.find((l) => l.code === 'hi')).toEqual({
      code: 'hi',
      name: 'Hindi',
      nativeName: 'हिन्दी',
    })
  })
})
