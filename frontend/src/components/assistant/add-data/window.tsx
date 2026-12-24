import { useCallback, useEffect, useRef } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { DocumentTable } from '@/components/documents/document-list'
import { DocumentReview } from '@/components/documents/document-review'
import { DocumentUpload } from '@/components/documents/document-upload'
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog'
import { effectiveState } from '@/lib/access'
import { showBill, showSheet, showStart, takeWaiting, useAddData } from '@/lib/assistant/add-data'
import { useFeatures } from '@/lib/session'

import { SheetFlow } from './sheet-flow'

// DESIGN.md: 44px under a finger.
const TOUCH =
  'pointer-coarse:**:data-[slot=button]:min-h-11 pointer-coarse:**:data-[slot=button]:min-w-11 pointer-coarse:**:data-[slot=combobox-clear]:size-11 pointer-coarse:**:data-[slot=combobox-trigger]:min-h-11 pointer-coarse:**:data-[slot=combobox-trigger]:has-[+[data-slot=combobox-clear]]:pr-12 pointer-coarse:**:data-[slot=dialog-close]:size-11 pointer-coarse:**:data-[slot=input]:min-h-11 pointer-coarse:**:data-[slot=select-trigger]:min-h-11 pointer-coarse:**:data-[slot=tabs-list]:h-auto! pointer-coarse:**:data-[slot=tabs-trigger]:min-h-11'

/** Where bills and spreadsheets are added from the assistant. It keeps its contents while it is
 * closed, so uploads go on and a half-checked spreadsheet is still there. */
export default function AddDataWindow() {
  const t = useTranslations('assistant.addData')
  const { open, view, waiting } = useAddData()
  const sheets = effectiveState(useFeatures(), 'ghg.bulk_import') === 'enabled'

  const openSheet = useCallback(
    (file: File, siteId: string) => {
      if (!showSheet(file, siteId)) {
        const { view: held } = useAddData.getState()
        toast.error(t('oneSheet', { name: held.kind === 'sheet' ? held.file.name : '' }))
      }
    },
    [t],
  )
  // A bill dropped on the assistant shows in the list, unless a spreadsheet would be left.
  useEffect(() => {
    if (waiting.length && useAddData.getState().view.kind === 'bill') showStart()
  }, [waiting])

  // Going to a bill or back takes the pressed button away. A spreadsheet moves the focus itself.
  const title = useRef<HTMLHeadingElement>(null)
  const place = view.kind === 'bill' ? view.id : view.kind
  const shown = useRef(place)
  useEffect(() => {
    if (shown.current === place) return
    shown.current = place
    if (place !== 'sheet') title.current?.focus()
  }, [place])

  return (
    <Dialog open={open} onOpenChange={(next) => useAddData.setState({ open: next })}>
      <DialogContent
        keepMounted
        className={`flex h-svh max-w-none flex-col rounded-none sm:h-[min(54rem,calc(100svh-2rem))] sm:max-w-[min(76rem,calc(100%-2rem))] sm:rounded-xl ${TOUCH}`}
      >
        <DialogTitle ref={title} tabIndex={-1} className="pr-10 leading-8 outline-none">
          {t('title')}
        </DialogTitle>
        <div
          hidden={view.kind !== 'start'}
          className="-mx-1 min-h-0 flex-1 overflow-y-auto overscroll-contain px-1 pb-1"
        >
          <DocumentUpload
            onSheet={sheets ? openSheet : undefined}
            waiting={waiting.length}
            takeFiles={takeWaiting}
          />
          <section aria-labelledby="add-data-recent" className="grid gap-2">
            <h2 id="add-data-recent" className="font-medium">
              {t('recent')}
            </h2>
            <DocumentTable onOpen={showBill} />
          </section>
        </div>
        {view.kind === 'bill' && (
          <div className="-mx-1 min-h-0 flex-1 overflow-y-auto overscroll-contain px-1 pb-1">
            <DocumentReview key={view.id} documentId={view.id} onBack={showStart} />
          </div>
        )}
        {view.kind === 'sheet' && (
          <SheetFlow
            key={view.id}
            id={view.id}
            file={view.file}
            siteId={view.siteId}
            onLeave={showStart}
            onDone={() => {
              showStart()
              useAddData.setState({ open: false })
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  )
}
