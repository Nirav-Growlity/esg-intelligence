import { useQueryClient } from '@tanstack/react-query'
import { RotateCcw, Undo2 } from 'lucide-react'
import { type ClipboardEvent, type KeyboardEvent, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import {
  getIntensityFuelCvSettingsQueryKey,
  useIntensityFuelCvSettings,
  useIntensitySaveFuelCvSettings,
} from '@/api/generated/intensity/intensity'
import type { FuelCvSettingOut } from '@/api/generated/model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { errorMessage } from '@/lib/errors'
import { changes, type Draft, type Drafts, rowKey, shown, status } from '@/lib/intensity/cv'
import { pulse } from '@/lib/motion'

/** Today's number boxes refuse exponents and signs (CVSettingsModal.tsx). */
const blockSigns = {
  onKeyDown: (event: KeyboardEvent<HTMLInputElement>) => {
    if (['e', 'E', '+', '-'].includes(event.key)) event.preventDefault()
  },
  onPaste: (event: ClipboardEvent<HTMLInputElement>) => {
    if (/[eE+-]/.test(event.clipboardData.getData('text'))) event.preventDefault()
  },
}

/** A site's own calorific values for the fuels its Q1 entries use (today's CV settings), saved
 * together. Saved entries keep their energy until they are saved again, as today. */
export function CvSettings({ siteId }: { siteId: string }) {
  const t = useTranslations('intensity.cv')
  const queryClient = useQueryClient()
  const query = useIntensityFuelCvSettings({ siteId })
  const save = useIntensitySaveFuelCvSettings()
  const [drafts, setDrafts] = useState<Drafts>({})
  const saveButton = useRef<HTMLButtonElement>(null)
  const rows = query.data?.items ?? []
  const pending = changes(rows, drafts)

  const edit = (row: FuelCvSettingOut, next: Draft | undefined) =>
    setDrafts((prev) => {
      const others = Object.entries(prev).filter(([key]) => key !== rowKey(row))
      return Object.fromEntries(next ? [...others, [rowKey(row), next]] : others)
    })

  const submit = async () => {
    try {
      await save.mutateAsync({ data: { siteId, updates: pending } })
      await queryClient.invalidateQueries({ queryKey: getIntensityFuelCvSettingsQueryKey() })
      setDrafts({})
      toast.success(t('saved'))
      pulse(saveButton.current)
    } catch (error) {
      // The changes before the failed one are saved.
      void queryClient.invalidateQueries({ queryKey: getIntensityFuelCvSettingsQueryKey() })
      toast.error(errorMessage(error, t('failed')))
    }
  }

  if (query.error instanceof ApiError && query.error.status === 403) {
    return <p className="text-sm text-muted-foreground">{t('refused')}</p>
  }
  if (query.isError) {
    return <p className="text-sm text-muted-foreground">{t('loadFailed')}</p>
  }

  return (
    <div className="grid gap-4">
      <div className="overflow-x-auto rounded-lg border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t('fuel')}</TableHead>
              <TableHead>{t('unit')}</TableHead>
              <TableHead>{t('netCv')}</TableHead>
              <TableHead>{t('grossCv')}</TableHead>
              <TableHead>{t('status')}</TableHead>
              <TableHead className="text-right">
                <span className="sr-only">{t('action')}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {!query.data ? (
              Array.from({ length: 4 }, (_, i) => (
                <TableRow key={i}>
                  <TableCell colSpan={6}>
                    <Skeleton className="h-8 w-full" />
                  </TableCell>
                </TableRow>
              ))
            ) : rows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">
                  {t('empty')}
                </TableCell>
              </TableRow>
            ) : (
              rows.map((row) => (
                <CvRow
                  key={rowKey(row)}
                  row={row}
                  draft={drafts[rowKey(row)]}
                  onDraft={(next) => edit(row, next)}
                />
              ))
            )}
          </TableBody>
        </Table>
      </div>
      {rows.length > 0 && (
        <div>
          <Button
            ref={saveButton}
            disabled={pending.length === 0}
            pending={save.isPending}
            onClick={() => void submit()}
          >
            {save.isPending ? t('saving') : t('save')}
          </Button>
        </div>
      )}
    </div>
  )
}

function CvRow({
  row,
  draft,
  onDraft,
}: {
  row: FuelCvSettingOut
  draft: Draft | undefined
  onDraft: (next: Draft | undefined) => void
}) {
  const t = useTranslations('intensity.cv')
  const values = shown(row, draft)
  const state = status(row, draft)
  const resetting = state === 'resetting'
  const id = rowKey(row)

  const input = (field: 'net' | 'gross', label: string, fallback: string | null) => (
    <div className="grid gap-1">
      <Input
        type="number"
        inputMode="decimal"
        step="0.000001"
        min={0}
        aria-label={`${row.fuelName} ${row.unitLabel} ${label}`}
        value={field === 'net' ? values.net : values.gross}
        disabled={resetting}
        onChange={(event) => onDraft({ ...draft, [field]: event.target.value })}
        className="w-28 tabular-nums"
        {...blockSigns}
      />
      {fallback !== null && (
        <span className="text-xs text-muted-foreground tabular-nums">
          {t('defaultValue', { value: fallback })}
        </span>
      )}
    </div>
  )

  return (
    <TableRow data-key={id}>
      <TableCell>
        <p className="font-medium">{row.fuelName}</p>
        <p className="text-xs text-muted-foreground">{t('entries', { count: row.entryCount })}</p>
      </TableCell>
      <TableCell className="text-sm">{row.unitLabel}</TableCell>
      <TableCell>{input('net', t('netCv'), row.systemNetCv)}</TableCell>
      <TableCell>{input('gross', t('grossCv'), row.systemGrossCv)}</TableCell>
      <TableCell>
        <Badge
          variant={state === 'custom' ? 'default' : state === 'resetting' ? 'outline' : 'secondary'}
        >
          {t(state)}
        </Badge>
      </TableCell>
      <TableCell>
        <div className="flex justify-end">
          {resetting ? (
            <Button variant="ghost" size="sm" onClick={() => onDraft(undefined)}>
              <Undo2 data-icon="inline-start" />
              {t('undo')}
            </Button>
          ) : (
            state === 'custom' && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onDraft(row.isCustom ? { reset: true } : undefined)}
              >
                <RotateCcw data-icon="inline-start" />
                {t('reset')}
              </Button>
            )
          )}
        </div>
      </TableCell>
    </TableRow>
  )
}
