import { createFileRoute } from '@tanstack/react-router'

import { DocumentList } from '@/components/documents/document-list'

/** Bills and invoices sent to be read into entries (ADR 0037). */
export const Route = createFileRoute('/_org/documents/')({ component: DocumentList })
