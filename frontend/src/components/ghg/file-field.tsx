import AwsS3 from '@uppy/aws-s3'
import Uppy from '@uppy/core'
import { UppyContextProvider, useDropzone, useUppyEvent, useUppyState } from '@uppy/react'
import { FileText, Upload, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { ghgStartUpload, getGhgEntryDocumentUrl } from '@/api/generated/ghg/ghg'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { errorMessage } from '@/lib/errors'
import type { FormField } from '@/lib/ghg/form-engine'
import { cn } from '@/lib/utils'

// FileUpload.tsx:13: 5 MB unless the field sets its own limit.
const DEFAULT_MAX_SIZE = 5242880

/** Where `ghg.start_upload` files the object: an edit keeps the entry's own site and month. */
export interface UploadTarget {
  siteId: string
  month: number
  year: number
  questionCode: string
}

/** The file an entry being edited already has. */
export interface CurrentFile {
  entryId: string
  key: string
  name: string
}

interface Picked {
  uploadId: string
  name: string
}

function newUppy(field: FormField, started: Map<string, string>, refusals: Map<string, unknown>) {
  const accept = field.file?.accept
  const uppy = new Uppy({
    autoProceed: true,
    restrictions: {
      maxNumberOfFiles: 1,
      allowedFileTypes: accept ? accept.split(',').map((type) => type.trim()) : null,
      maxFileSize: field.file?.maxSize ?? DEFAULT_MAX_SIZE,
    },
  })
  // The server names the object and signs one PUT for it (ADR 0003 B6); the key Uppy asks for is
  // only the file's id, to find the file again here.
  uppy.use(AwsS3, {
    shouldUseMultipart: false,
    allowedMetaFields: false,
    generateObjectKey: (file) => file.id,
    signRequest: async (request) => {
      const file = uppy.getFile(request.key)
      if (request.method !== 'PUT') throw new Error(`Unexpected ${request.method}`)
      const { siteId, month, year, questionCode } = file.meta
      try {
        const { result } = await ghgStartUpload(
          { siteId, month, year, questionCode, fileName: file.name, size: file.size },
          { dryRun: false },
        )
        if (!result.uploadId || !result.url) throw new Error('No upload link')
        started.set(file.id, result.uploadId)
        // A one-time link of the declared length: the headers carry its type and `If-None-Match`.
        return { url: result.url, headers: result.headers }
      } catch (error) {
        refusals.set(file.id, error)
        throw error
      }
    },
  })
  return uppy
}

/** The Supporting Document: uploads on pick and holds the upload's id, the current file's key
 * while it stays, or null once removed (FileUpload.tsx). */
export function FileField(props: {
  id: string
  field: FormField
  value: unknown
  current: CurrentFile | null
  target: UploadTarget
  invalid: boolean
  onChange: (value: string | null) => void
  onBusy: (busy: boolean) => void
  onProblem: (message: string | null) => void
}) {
  const [started] = useState(() => new Map<string, string>())
  const [refusals] = useState(() => new Map<string, unknown>())
  const [uppy] = useState(() => newUppy(props.field, started, refusals))
  const { siteId, month, year, questionCode } = props.target
  // A picked file takes these as its meta, which the signing step reads.
  useEffect(() => {
    uppy.setMeta({ siteId, month, year, questionCode })
  }, [uppy, siteId, month, year, questionCode])
  return (
    <UppyContextProvider uppy={uppy}>
      <FileControl {...props} uppy={uppy} started={started} refusals={refusals} />
    </UppyContextProvider>
  )
}

function FileControl({
  id,
  field,
  value,
  current,
  invalid,
  onChange,
  onBusy,
  onProblem,
  uppy,
  started,
  refusals,
}: Parameters<typeof FileField>[0] & {
  uppy: Uppy
  started: Map<string, string>
  refusals: Map<string, unknown>
}) {
  const t = useTranslations('ghg.form.file')
  const files = useUppyState(uppy, (state) => state.files)
  const sending = Object.values(files).find((file) => !file.progress.uploadComplete && !file.error)
  const [picked, setPicked] = useState<Picked | null>(null)
  const [dragging, setDragging] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  const busy = Boolean(sending)
  useEffect(() => {
    onBusy(busy)
  }, [busy, onBusy])
  // A field hidden mid-upload stops it, and the form may save again.
  useEffect(
    () => () => {
      uppy.cancelAll()
      onBusy(false)
    },
    [uppy, onBusy],
  )

  const replace = () => {
    uppy.clear()
    started.clear()
    refusals.clear()
    onProblem(null)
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
    const maxSize = field.file?.maxSize ?? DEFAULT_MAX_SIZE
    onProblem(
      file && (file.size ?? 0) > maxSize
        ? // FileUpload.tsx:41: the browser's own words, not the form's maxSizeMessage.
          t('tooLarge', { size: (maxSize / 1024 / 1024).toFixed(2) })
        : t('wrongType'),
    )
  })
  useUppyEvent(uppy, 'upload-success', (file) => {
    const uploadId = file ? started.get(file.id) : undefined
    if (!file || !uploadId) return
    setPicked({ uploadId, name: file.name })
    onChange(uploadId)
    uppy.clear()
  })
  useUppyEvent(uppy, 'upload-error', (file) => {
    const refusal = file ? refusals.get(file.id) : undefined
    onProblem(errorMessage(refusal, t('failed')))
    uppy.clear()
  })

  const cancel = () => {
    uppy.cancelAll()
    replace()
  }
  const remove = () => {
    setPicked(null)
    onProblem(null)
    onChange(null)
  }

  const inputProps = getInputProps()
  const fileInput = <input {...inputProps} ref={input} className="hidden" />

  let name: string | null = null
  let link: string | null = null
  let state: 'current' | 'selected' | null = null
  if (current && value === current.key) {
    name = current.name
    link = getGhgEntryDocumentUrl(current.entryId)
    state = 'current'
  } else if (picked && value === picked.uploadId) {
    name = picked.name
    state = 'selected'
  }

  if (sending || name) {
    const percent = sending?.progress.percentage ?? 0
    const drop = getRootProps()
    return (
      <div
        onDragEnter={drop.onDragEnter}
        onDragOver={drop.onDragOver}
        onDragLeave={drop.onDragLeave}
        onDrop={drop.onDrop}
        className={cn(
          'flex h-14 min-w-0 items-center gap-3 rounded-xl border border-transparent bg-field pr-2 pl-4 text-sm shadow-well transition-colors',
          dragging && 'border-primary bg-primary/5',
          invalid && 'border-destructive ring-3 ring-destructive/20',
        )}
      >
        {sending ? (
          <Spinner className="size-4 shrink-0 text-muted-foreground" />
        ) : (
          <FileText className="size-4 shrink-0 text-muted-foreground" aria-hidden />
        )}
        <span className="min-w-0 flex-1 truncate">
          {sending ? (
            <span aria-live="polite">
              {sending.name}
              <span className="ml-2 text-muted-foreground tabular-nums">{percent}%</span>
            </span>
          ) : (
            <>
              <span className="text-muted-foreground">{t(state ?? 'selected')}: </span>
              {link ? (
                <a
                  href={link}
                  className="font-medium text-primary underline-offset-4 hover:underline"
                >
                  {name}
                </a>
              ) : (
                <span className="font-medium">{name}</span>
              )}
            </>
          )}
        </span>
        {sending ? (
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            aria-label={t('cancel')}
            onClick={cancel}
          >
            <X />
          </Button>
        ) : (
          <>
            <Button
              id={id}
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => input.current?.click()}
            >
              {t('replace')}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon-xs"
              aria-label={t('remove')}
              onClick={remove}
            >
              <X />
            </Button>
          </>
        )}
        {fileInput}
      </div>
    )
  }

  return (
    <>
      <div
        {...getRootProps()}
        id={id}
        role="button"
        tabIndex={0}
        aria-invalid={invalid || undefined}
        className={cn(
          'group flex h-14 cursor-pointer items-center gap-3 rounded-xl border border-dashed border-muted-foreground/35 bg-field px-3 text-sm font-medium transition-colors outline-none',
          'hover:border-primary focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/25',
          dragging && 'border-primary bg-primary/5',
          invalid && 'border-destructive ring-3 ring-destructive/20',
        )}
      >
        <span
          aria-hidden
          className="grid size-8 shrink-0 place-items-center rounded-lg bg-linear-to-b from-raised-top to-raised text-muted-foreground shadow-raised transition-colors group-hover:text-primary"
        >
          <Upload className="size-4" />
        </span>
        <span className="truncate">{t('drop')}</span>
      </div>
      {fileInput}
    </>
  )
}
