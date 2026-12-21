import type { ReactNode } from 'react'

import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import { TableCell, TableRow } from '@/components/ui/table'

// Columns hold text of different lengths, so the bars differ too; a fixed cycle keeps them still
// between renders.
const WIDTHS = ['w-32', 'w-24', 'w-36', 'w-20', 'w-28', 'w-16'] as const

/** Placeholder rows as tall as the real ones: 44 px for rows with small buttons in them, 36 px for
 * text-only rows (`plain`). */
export function TableSkeleton({
  columns,
  rows = 5,
  plain = false,
}: {
  columns: number
  rows?: number
  plain?: boolean
}) {
  return Array.from({ length: rows }, (_, row) => (
    <TableRow key={row} className="hover:bg-transparent">
      {Array.from({ length: columns }, (_, cell) => (
        <TableCell key={cell} className={plain ? 'h-9' : 'h-11'}>
          <Skeleton className={`h-4 max-w-full ${WIDTHS[cell % WIDTHS.length]}`} />
        </TableCell>
      ))}
    </TableRow>
  ))
}

/** One full-width row for the empty and error states of a table. A table wider than its box
 * scrolls, so the message keeps to the visible part (its container, `index.css`), less the
 * cell's padding. */
export function TableMessage({ columns, children }: { columns: number; children: ReactNode }) {
  return (
    <TableRow className="hover:bg-transparent">
      <TableCell colSpan={columns} className="py-6 whitespace-normal">
        <Empty data-table-message className="sticky left-0 w-[min(100%,calc(100cqw-1rem))] p-3">
          <EmptyDescription>{children}</EmptyDescription>
        </Empty>
      </TableCell>
    </TableRow>
  )
}
