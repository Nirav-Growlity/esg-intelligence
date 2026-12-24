/** Claude's reading of the words that name no option (ADR 0040). Only the words, their field and
 * its options are sent; what comes back is shown for the person to confirm. */
import type { SheetWords, SheetWordsIn } from '@/api/generated/model'

import { type Choices, SITE, type Word } from './rows'

// The server's own limits (backend/assistant/sheets.py).
const MAX_WORDS = 200
const MAX_ALL_WORDS = 400
const MAX_GROUPS = 40
const MAX_OPTIONS = 600

const cut = (text: string, length: number) => Array.from(text).slice(0, length).join('')

/** A list's answer can open the next one (a fuel its units), so it asks list by list until no
 * word is new. Every word it asked for gets a choice, `null` when none was found; `failed` when
 * an answer did not come. */
export async function suggest(
  wordsWith: (choices: Choices) => readonly Word[],
  before: Choices,
  ask: (data: SheetWordsIn) => Promise<SheetWords>,
): Promise<{ choices: Choices; failed: boolean }> {
  const choices = new Map(before)
  for (;;) {
    const open = wordsWith(choices).filter(
      // The organization's own site names stay here.
      ({ key, text, value, field, options }) =>
        text &&
        value === null &&
        field.id !== SITE &&
        !choices.has(key) &&
        options.length <= MAX_OPTIONS,
    )
    if (!open.length) return { choices, failed: false }
    const { field } = open[0]
    const groups = new Map<string, Word[]>()
    let count = 0
    for (const word of open) {
      if (word.field.id !== field.id) continue
      const list = JSON.stringify(word.options.map((o) => o.value))
      const group = groups.get(list) ?? []
      if (!groups.has(list) && groups.size === MAX_GROUPS) continue
      if (group.length === MAX_WORDS || count === MAX_ALL_WORDS) continue
      groups.set(list, [...group, word])
      count += 1
    }
    const asked = [...groups.values()]
    let matches: SheetWords['matches']
    try {
      const answer = await ask({
        field: cut(field.label || field.id, 200),
        groups: asked.map((words) => ({
          words: words.map((word) => cut(word.text, 80)),
          options: words[0].options.map((o) =>
            cut(o.group ? `${o.group} - ${o.label}` : o.label, 200),
          ),
        })),
      })
      if (answer.error) return { choices, failed: true }
      matches = answer.matches
    } catch {
      return { choices, failed: true }
    }
    asked.forEach((words, g) => {
      words.forEach((word, w) => {
        const at = matches.at(g)?.at(w) ?? null
        choices.set(word.key, at === null ? null : (word.options.at(at)?.value ?? null))
      })
    })
  }
}
