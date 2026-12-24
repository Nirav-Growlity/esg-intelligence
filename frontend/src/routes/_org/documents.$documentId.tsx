import { createFileRoute } from '@tanstack/react-router'

import { DocumentReview } from '@/components/documents/document-review'

/** One bill beside the entries read from it, to correct and confirm (ADR 0037). */
export const Route = createFileRoute('/_org/documents/$documentId')({
  component: DocumentReviewPage,
})

function DocumentReviewPage() {
  const { documentId } = Route.useParams()
  return <DocumentReview key={documentId} documentId={documentId} />
}
