import { type SyntheticEvent, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useFactorsStartDraft } from '@/api/generated/factors/factors'
import { useRefreshFactors } from '@/components/factors/hooks'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/errors'
import { type Method, parseMultiplier } from '@/lib/factors'

// Today's clone offers a 1:1 copy and +2.5% (CloneEfModal).
const PRESETS = [
  { key: 'copy', value: '1.0' },
  { key: 'plus', value: '1.025' },
] as const

/** Starts a draft of (method, question, year) from the set in effect, optionally scaled. */
export function NewDraftDialog({
  open,
  onOpenChange,
  method,
  question,
  year,
  onStarted,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  method: Method
  question: string
  year: number
  onStarted: () => void
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const refresh = useRefreshFactors()
  const start = useFactorsStartDraft()
  const [multiplier, setMultiplier] = useState('')
  const [error, setError] = useState<string | null>(null)

  const change = (next: boolean) => {
    if (!next) {
      setMultiplier('')
      setError(null)
    }
    onOpenChange(next)
  }

  const submit = async (event: SyntheticEvent) => {
    event.preventDefault()
    const parsed = parseMultiplier(multiplier)
    if (!parsed.ok) {
      setError(t('edit.invalidNumber'))
      return
    }
    try {
      const { result } = await start.mutateAsync({
        data: { method, questionCode: question, year, multiplier: parsed.value },
      })
      toast.success(t('newDraft.started', { revision: result.revision }))
      await refresh()
      change(false)
      onStarted()
    } catch (err) {
      toast.error(errorMessage(err, tc('somethingWrong')))
    }
  }

  return (
    <Dialog open={open} onOpenChange={change}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t('newDraft.title', { question, year })}</DialogTitle>
        </DialogHeader>
        <form id="new-draft" onSubmit={(e) => void submit(e)} noValidate>
          <Field data-invalid={!!error}>
            <FieldLabel htmlFor="draft-multiplier">{t('newDraft.multiplier')}</FieldLabel>
            <div className="flex gap-2">
              <Input
                id="draft-multiplier"
                inputMode="decimal"
                placeholder="1"
                autoComplete="off"
                aria-invalid={!!error}
                value={multiplier}
                onChange={(e) => {
                  setMultiplier(e.target.value)
                  setError(null)
                }}
                className="tabular-nums"
              />
              {PRESETS.map((preset) => (
                <Button
                  key={preset.key}
                  type="button"
                  variant={multiplier === preset.value ? 'secondary' : 'outline'}
                  aria-pressed={multiplier === preset.value}
                  onClick={() => {
                    setMultiplier(preset.value)
                    setError(null)
                  }}
                >
                  {t(`newDraft.${preset.key}`)}
                </Button>
              ))}
            </div>
            <FieldError>{error}</FieldError>
          </Field>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => change(false)}>
            {tc('cancel')}
          </Button>
          <Button type="submit" form="new-draft" pending={start.isPending}>
            {start.isPending ? t('newDraft.starting') : t('newDraft.submit')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
