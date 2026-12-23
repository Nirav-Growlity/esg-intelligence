import { useTranslations } from 'use-intl'

import { useProtocolMetadata } from './api'
import { methodologyTitle } from './protocol'
import type { Step } from './questions'

/** "Category 2: Capital Goods" as "Capital Goods" (ADR 0034). Every language puts the number
 * before a colon, some of them a full-width one. */
export const withoutCategoryNumber = (name: string) =>
  name.replace(/^[^:：]*\d+[^:：]*[:：]\s*/, '')

/** A step's names: the question's, or the category's with its methodology, which the
 * messages name, else the form's option, else the key in title case. */
export function useStepNames(year: number, protocol: boolean) {
  const t = useTranslations('ghg')
  const metadata = useProtocolMetadata(year, protocol).data
  const methodologyName = (code: string, methodology: string) => {
    if (t.has(`methodologies.${methodology}`)) return t(`methodologies.${methodology}`)
    const option = metadata
      ?.find((c) => c.code === code)
      ?.methodologies.find((o) => o.value === methodology)
    return option?.label.trim() || methodologyTitle(methodology)
  }
  const withMethodology = (text: string, { code, methodology }: Step) =>
    methodology ? `${text} - ${methodologyName(code, methodology)}` : text
  return {
    methodologyName,
    // The question list and its jump button say the scope beside the name. An imported row can
    // hold a code the app has no question for.
    listName: (code: string) =>
      t.has(`questions.${code}.name`) ? withoutCategoryNumber(t(`questions.${code}.name`)) : code,
    name: (step: Step) => withMethodology(t(`questions.${step.code}.name`), step),
    title: (step: Step) => withMethodology(t(`questions.${step.code}.title`), step),
    // The footer names the question or category alone (AssessmentFooterV2.tsx:153).
    footerName: (step: Step) => t(`questions.${step.code}.name`),
  }
}
