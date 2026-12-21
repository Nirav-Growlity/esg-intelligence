import Uppy from '@uppy/core'
import { UppyContextProvider, useDropzone, useUppyEvent, useUppyState } from '@uppy/react'
import { FileSpreadsheet, Upload, X } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useFactorsImportWorkbook } from '@/api/generated/factors/factors'
import type { ImportWorkbookOut } from '@/api/generated/model'
import { useRefreshFactors } from '@/components/factors/hooks'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { errorMessage } from '@/lib/errors'
import { cn } from '@/lib/utils'

// The server's own limit on the upload (factors/operations/workbook.py, MAX_BYTES).
const MAX_BYTES = 10 * 1024 * 1024

function newUppy() {
  return new Uppy({
    autoProceed: false,
    restrictions: { maxNumberOfFiles: 1, allowedFileTypes: ['.xlsx'], maxFileSize: MAX_BYTES },
  })
}

/** Checks a DESNZ flat file with a dry run, then imports it into every DEFRA draft of its year. */
export function ImportDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const t = useTranslations('factors.import')
  const [uppy] = useState(newUppy)
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) uppy.clear()
        onOpenChange(next)
      }}
    >
      <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t('title')}</DialogTitle>
        </DialogHeader>
        <UppyContextProvider uppy={uppy}>
          <ImportSteps
            uppy={uppy}
            onDone={() => {
              uppy.clear()
              onOpenChange(false)
            }}
          />
        </UppyContextProvider>
      </DialogContent>
    </Dialog>
  )
}

function ImportSteps({ uppy, onDone }: { uppy: Uppy; onDone: () => void }) {
  const t = useTranslations('factors.import')
  const tc = useTranslations('app.common')
  const refresh = useRefreshFactors()
  const importWorkbook = useFactorsImportWorkbook()
  const files = useUppyState(uppy, (state) => state.files)
  const picked = Object.values(files).at(0)
  const [problem, setProblem] = useState<string | null>(null)
  const [preview, setPreview] = useState<ImportWorkbookOut | null>(null)
  const [dragging, setDragging] = useState(false)

  // One file at a time: a new pick replaces the old one before Uppy checks the limit.
  const replace = () => {
    uppy.clear()
    setProblem(null)
    setPreview(null)
  }
  const { getRootProps, getInputProps } = useDropzone({
    onDrop: () => {
      setDragging(false)
      replace()
    },
    onFileInputChange: replace,
    onDragEnter: () => setDragging(true),
    onDragLeave: () => setDragging(false),
  })
  useUppyEvent(uppy, 'restriction-failed', (file) => {
    setProblem(file && (file.size ?? 0) > MAX_BYTES ? t('tooLarge') : t('wrongType'))
  })

  const send = async (dryRun: boolean) => {
    const file = picked?.data
    if (!(file instanceof Blob)) return
    try {
      const { result } = await importWorkbook.mutateAsync({
        data: { file },
        params: { dryRun },
      })
      if (dryRun) {
        setPreview(result)
        return
      }
      toast.success(t('imported'))
      await refresh()
      onDone()
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    }
  }

  const busy = importWorkbook.isPending
  return (
    <>
      {preview ? (
        <ImportPreview preview={preview} />
      ) : picked ? (
        <div className="flex items-center gap-3 rounded-lg border bg-muted/40 px-3 py-2.5">
          <FileSpreadsheet className="size-5 shrink-0 text-muted-foreground" aria-hidden />
          <span className="min-w-0 flex-1 truncate text-sm font-medium">{picked.name}</span>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={t('remove')}
            disabled={busy}
            onClick={replace}
          >
            <X />
          </Button>
        </div>
      ) : (
        <div className="grid gap-2">
          <div
            {...getRootProps()}
            role="button"
            tabIndex={0}
            aria-label={t('choose')}
            aria-describedby={problem ? 'import-problem' : undefined}
            className={cn(
              'grid cursor-pointer place-items-center gap-2 rounded-xl border border-dashed px-6 py-10 text-center outline-none',
              'transition-colors hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50',
              dragging && 'border-primary bg-primary/5',
            )}
          >
            <Upload className="size-6 text-muted-foreground" aria-hidden />
            <span className="text-sm">{t('drop')}</span>
          </div>
          <input {...getInputProps()} className="hidden" />
          {problem && (
            <p id="import-problem" role="alert" className="text-sm text-destructive">
              {problem}
            </p>
          )}
        </div>
      )}
      <DialogFooter>
        {preview ? (
          <>
            <Button variant="outline" disabled={busy} onClick={replace}>
              {t('back')}
            </Button>
            <Button
              disabled={!preview.drafts.length}
              pending={busy}
              onClick={() => void send(false)}
            >
              {busy ? t('importing') : t('submit')}
            </Button>
          </>
        ) : (
          <Button disabled={!picked} pending={busy} onClick={() => void send(true)}>
            {busy ? t('checking') : t('check')}
          </Button>
        )}
      </DialogFooter>
    </>
  )
}

function ImportPreview({ preview }: { preview: ImportWorkbookOut }) {
  const t = useTranslations('factors')
  const counts = ['changed', 'unchanged', 'empty', 'renamed', 'missing'] as const
  return (
    <div className="grid gap-4">
      <div className="grid gap-0.5">
        <span className="font-medium">
          {t('import.result', { year: preview.year, version: preview.version })}
        </span>
        <span className="text-sm text-muted-foreground tabular-nums">
          {t('import.unmapped', { count: preview.unmapped })}
        </span>
        {preview.skipped.length > 0 && (
          <span className="text-sm text-muted-foreground">
            {t('import.skipped', { codes: preview.skipped.join(', ') })}
          </span>
        )}
      </div>
      {preview.drafts.length ? (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/50 hover:bg-muted/50">
                <TableHead>{t('columns.question')}</TableHead>
                <TableHead>{t('columns.draft')}</TableHead>
                {counts.map((key) => (
                  <TableHead key={key} className="text-right">
                    {t(`columns.${key}`)}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {preview.drafts.map((draft) => (
                <TableRow key={draft.questionCode}>
                  <TableCell className="font-medium">{draft.questionCode}</TableCell>
                  <TableCell className="text-muted-foreground tabular-nums">
                    {draft.started
                      ? t('import.newDraft', { revision: draft.revision })
                      : t('import.openDraft', { revision: draft.revision })}
                  </TableCell>
                  {counts.map((key) => (
                    <TableCell
                      key={key}
                      className={cn(
                        'text-right tabular-nums',
                        draft[key] === 0 && 'text-muted-foreground',
                      )}
                    >
                      {draft[key]}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{t('import.noDrafts')}</p>
      )}
    </div>
  )
}
