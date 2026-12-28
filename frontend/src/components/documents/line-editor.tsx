import { useMemo, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { agentsEdit } from '@/api/generated/agents/agents'
import { documentsCompleteLine } from '@/api/generated/documents/documents'
import type { DocumentLineRow } from '@/api/generated/model'
import { useSitesList } from '@/api/generated/sites/sites'
import { EntryForm } from '@/components/ghg/entry-form'
import { PeriodPicker } from '@/components/period-picker'
import { SearchSelect } from '@/components/search-select'
import { Field, FieldLabel } from '@/components/ui/field'
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import { effectiveState } from '@/lib/access'
import { monthsOf } from '@/lib/documents'
import { useFormConfig } from '@/lib/ghg/api'
import type { Values } from '@/lib/ghg/form-engine'
import { FIRST_ENTRY_YEAR } from '@/lib/ghg/place'
import { CATEGORIES, featureFor, QUESTIONS } from '@/lib/ghg/questions'
import { calendarNow } from '@/lib/period'
import { useFeatures } from '@/lib/session'

// The Transmission & Distribution entry is made from its electricity entry, never by hand.
const CODES = [...QUESTIONS, ...CATEGORIES].map((q) => q.code).filter((code) => code !== 'Q17')

/** The question's own form over what was read, for a line the reader got wrong or could not
 * settle. Saving leaves it ready to confirm; it saves no entry. */
export function LineEditor({
  line,
  onClose,
  onSaved,
}: {
  line: DocumentLineRow
  onClose: () => void
  onSaved: () => void
}) {
  const t = useTranslations('documents.editor')
  const tl = useTranslations('documents.line')
  const tq = useTranslations('ghg.questions')
  const features = useFeatures()
  const sites = useSitesList()
  const [siteId, setSiteId] = useState(line.siteId ?? '')
  const [code, setCode] = useState(line.questionCode)
  const [period, setPeriod] = useState(() => {
    if (line.year && line.month) return { year: line.year, month: line.month }
    return monthsOf(line.read.periodStart, line.read.periodEnd).at(-1) ?? calendarNow()
  })
  const config = useFormConfig(code, period.year, period.month)
  const values = useMemo(
    () => (code === line.questionCode ? line.formPayload : {}),
    [code, line.questionCode, line.formPayload],
  )
  const save = async (formPayload: Values) => {
    const entry = { siteId, year: period.year, month: period.month, questionCode: code }
    if (line.state === 'ready' && line.actionId) {
      await agentsEdit({ id: line.actionId, input: { ...entry, formPayload } }, { dryRun: false })
    } else {
      await documentsCompleteLine({ lineId: line.id, ...entry, formPayload }, { dryRun: false })
    }
    toast.success(t('saved'))
  }

  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-2xl">
        <SheetHeader>
          <SheetTitle>{t('title')}</SheetTitle>
        </SheetHeader>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-5 px-4 pb-6">
          <div className="grid grid-cols-[minmax(0,1fr)] gap-4 sm:grid-cols-2">
            <Field className="sm:col-span-full">
              <FieldLabel htmlFor="line-question">{t('question')}</FieldLabel>
              <SearchSelect
                id="line-question"
                value={code}
                onChange={setCode}
                options={CODES.filter(
                  (c) => effectiveState(features, featureFor(c)) === 'enabled',
                ).map((c) => ({ value: c, label: tq(`${c as 'Q1'}.name`) }))}
                placeholder={t('chooseQuestion')}
                emptyText={t('noQuestions')}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="line-site">{tl('site')}</FieldLabel>
              <SearchSelect
                id="line-site"
                value={siteId}
                onChange={setSiteId}
                options={(sites.data?.items ?? []).map((s) => ({ value: s.id, label: s.name }))}
                placeholder={tl('chooseSite')}
                emptyText={tl('noSites')}
              />
            </Field>
            <Field>
              <FieldLabel>{t('period')}</FieldLabel>
              <PeriodPicker
                month={String(period.month)}
                year={String(period.year)}
                firstYear={FIRST_ENTRY_YEAR}
                onChange={(next) =>
                  setPeriod({ year: Number(next.year), month: Number(next.month) })
                }
              />
            </Field>
          </div>
          {code && siteId && config.isPending && <Skeleton className="h-48 w-full" />}
          {code && config.isError && (
            <p role="alert" className="text-sm text-destructive">
              {t('noForm')}
            </p>
          )}
          {code && siteId && config.data && (
            <EntryForm
              // Another question or year is another form.
              key={`${code}-${period.year}`}
              config={config.data}
              step={{ code }}
              siteId={siteId}
              month={period.month}
              year={period.year}
              editing={null}
              proposal={{ values, save }}
              onDone={onSaved}
            />
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
