import AwsS3 from '@uppy/aws-s3'
import Uppy from '@uppy/core'
import { UppyContextProvider, useDropzone, useUppyEvent, useUppyState } from '@uppy/react'
import { useQueryClient } from '@tanstack/react-query'
import { Upload } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  documentsRead,
  documentsStartUpload,
  getDocumentsListQueryKey,
} from '@/api/generated/documents/documents'
import { useSitesList } from '@/api/generated/sites/sites'
import { SearchSelect } from '@/components/search-select'
import { Field, FieldLabel } from '@/components/ui/field'
import { Spinner } from '@/components/ui/spinner'
import { errorMessage } from '@/lib/errors'
import { isSheet, SHEET_TYPES } from '@/lib/sheets/file'
import { cn } from '@/lib/utils'

const MAX_SIZE = 5242880
const ACCEPT = ['.pdf', '.png', '.jpg', '.jpeg']

/** Takes a spreadsheet and the site chosen for it; bills alone go to be read. */
type OnSheet = (file: File, siteId: string) => void

function newUppy(id: string, started: Map<string, string>, refusals: Map<string, unknown>) {
  const uppy = new Uppy({
    // Its drop zone finds the file box by this name, and two can stand on one screen.
    id,
    autoProceed: true,
    restrictions: { allowedFileTypes: ACCEPT, maxFileSize: MAX_SIZE },
  })
  // The server names the object and signs one PUT for it, as for an entry's document
  // (components/ghg/file-field.tsx).
  uppy.use(AwsS3, {
    shouldUseMultipart: false,
    allowedMetaFields: false,
    generateObjectKey: (file) => file.id,
    signRequest: async (request) => {
      const file = uppy.getFile(request.key)
      if (request.method !== 'PUT') throw new Error(`Unexpected ${request.method}`)
      try {
        const { result } = await documentsStartUpload(
          { fileName: file.name, size: file.size ?? 0 },
          { dryRun: false },
        )
        if (!result.uploadId || !result.url) throw new Error('No upload link')
        started.set(file.id, result.uploadId)
        return { url: result.url, headers: result.headers }
      } catch (error) {
        refusals.set(file.id, error)
        throw error
      }
    },
  })
  return uppy
}

/** Sends bills to be read: any number at once, for one site or for the site each one names.
 * `takeFiles` gives those that were dropped elsewhere. */
export function DocumentUpload({
  onSheet,
  waiting = 0,
  takeFiles,
}: {
  onSheet?: OnSheet
  waiting?: number
  takeFiles?: () => File[]
}) {
  const [started] = useState(() => new Map<string, string>())
  const [refusals] = useState(() => new Map<string, unknown>())
  const id = useId()
  const [uppy] = useState(() => newUppy(id, started, refusals))
  useEffect(() => () => uppy.cancelAll(), [uppy])
  return (
    <UppyContextProvider uppy={uppy}>
      <UploadControl
        uppy={uppy}
        started={started}
        refusals={refusals}
        onSheet={onSheet}
        waiting={waiting}
        takeFiles={takeFiles}
      />
    </UppyContextProvider>
  )
}

function UploadControl({
  uppy,
  started,
  refusals,
  onSheet,
  waiting,
  takeFiles,
}: {
  uppy: Uppy
  started: Map<string, string>
  refusals: Map<string, unknown>
  onSheet?: OnSheet
  waiting: number
  takeFiles?: () => File[]
}) {
  const t = useTranslations('documents.upload')
  const ts = useTranslations('documents.line')
  const queryClient = useQueryClient()
  const sites = useSitesList()
  const id = useId()
  const [siteId, setSiteId] = useState('')
  const [dragging, setDragging] = useState(false)
  const files = useUppyState(uppy, (state) => state.files)
  const sending = Object.values(files).find((file) => !file.error)

  // A file keeps the site chosen when it was added. Uppy's own setMeta would move the ones
  // still waiting to the site picked next.
  useUppyEvent(uppy, 'file-added', (file) => uppy.setFileMeta(file.id, { siteId }))
  useUppyEvent(uppy, 'restriction-failed', (file) => {
    const name = file?.name ?? ''
    // A spreadsheet leaves the uploads this way, for its own window.
    if (onSheet && isSheet(name)) return
    const problem = (file?.size ?? 0) > MAX_SIZE ? 'tooLarge' : 'wrongType'
    toast.error(t(problem === 'wrongType' && onSheet ? 'wrongTypeOfAll' : problem, { name }))
  })
  useUppyEvent(uppy, 'upload-success', (file) => {
    const uploadId = file ? started.get(file.id) : undefined
    if (!file || !uploadId) return
    const chosen = file.meta.siteId
    documentsRead(
      { uploadId, siteId: typeof chosen === 'string' && chosen ? chosen : null },
      { dryRun: false },
    )
      .catch((error: unknown) => {
        toast.error(errorMessage(error, t('failed', { name: file.name })))
      })
      .finally(() => {
        uppy.removeFile(file.id)
        void queryClient.invalidateQueries({ queryKey: getDocumentsListQueryKey() })
      })
  })
  useUppyEvent(uppy, 'upload-error', (file) => {
    if (!file) return
    toast.error(errorMessage(refusals.get(file.id), t('failed', { name: file.name })))
    uppy.removeFile(file.id)
  })

  useEffect(() => {
    uppy.setOptions({
      restrictions: { allowedFileTypes: onSheet ? [...ACCEPT, ...SHEET_TYPES] : ACCEPT },
      onBeforeFileAdded: (file, known) => {
        if (onSheet && isSheet(file.name)) {
          onSheet(file.data as File, siteId)
          return false
        }
        return !Object.hasOwn(known, file.id)
      },
    })
  }, [uppy, onSheet, siteId])
  useEffect(() => {
    if (!waiting || !takeFiles) return
    // After the effects, which development runs twice: the first round's uploads are cancelled.
    const later = setTimeout(() => {
      uppy.addFiles(takeFiles().map((file) => ({ name: file.name, type: file.type, data: file })))
    })
    return () => clearTimeout(later)
  }, [uppy, waiting, takeFiles])

  const { getRootProps, getInputProps } = useDropzone({
    onDrop: () => setDragging(false),
    onDragEnter: () => setDragging(true),
    onDragLeave: () => setDragging(false),
  })

  const drop = t(onSheet ? 'dropAll' : 'drop')
  return (
    <div className="mb-6 grid gap-4 sm:grid-cols-[minmax(0,18rem)_minmax(0,1fr)]">
      <Field>
        <FieldLabel htmlFor={`${id}-site`}>{t('site')}</FieldLabel>
        <SearchSelect
          id={`${id}-site`}
          value={siteId}
          onChange={setSiteId}
          clearable
          options={(sites.data?.items ?? []).map((s) => ({ value: s.id, label: s.name }))}
          placeholder={t(onSheet ? 'anySiteOfAll' : 'anySite')}
          emptyText={ts('noSites')}
        />
      </Field>
      <Field>
        <FieldLabel htmlFor={`${id}-file`}>{t(onSheet ? 'files' : 'file')}</FieldLabel>
        <div
          {...getRootProps()}
          id={`${id}-file`}
          role="button"
          tabIndex={0}
          aria-label={drop}
          className={cn(
            'group flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border border-dashed border-muted-foreground/35 bg-field px-3 py-2 text-sm font-medium transition-colors outline-none',
            'hover:border-primary focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/25',
            dragging && 'border-primary bg-primary/5',
          )}
        >
          <span
            aria-hidden
            className="grid size-8 shrink-0 place-items-center rounded-lg bg-linear-to-b from-raised-top to-raised text-muted-foreground shadow-raised transition-colors group-hover:text-primary"
          >
            {sending ? <Spinner className="size-4" /> : <Upload className="size-4" />}
          </span>
          <span aria-live="polite" className="min-w-0 [overflow-wrap:anywhere]">
            {sending ? t('sending', { name: sending.name }) : drop}
          </span>
        </div>
        <input {...getInputProps()} multiple className="hidden" />
      </Field>
    </div>
  )
}
