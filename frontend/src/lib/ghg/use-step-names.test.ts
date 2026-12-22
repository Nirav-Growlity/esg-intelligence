import { expect, it } from 'vitest'

import { CATEGORIES } from './questions'
import { withoutCategoryNumber } from './use-step-names'

const files = import.meta.glob<{ questions: Record<string, { name: string }> }>(
  '../../../../messages/*/ghg.json',
  { eager: true, import: 'default' },
)

it('names every category without its number, in every language', () => {
  expect(Object.keys(files)).toHaveLength(14)
  for (const [file, { questions }] of Object.entries(files)) {
    for (const [i, { code }] of CATEGORIES.entries()) {
      const { name } = questions[code]
      const short = withoutCategoryNumber(name)
      expect(name, file).toContain(String(i + 1))
      expect(short, file).not.toMatch(/\d|[:：]/)
      expect(short.length, file).toBeGreaterThan(1)
      expect(name.endsWith(short), file).toBe(true)
    }
  }
})

it('leaves a DEFRA question as it is', () => {
  expect(withoutCategoryNumber('Transmission & Distribution Loss')).toBe(
    'Transmission & Distribution Loss',
  )
})
