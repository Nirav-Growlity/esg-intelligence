import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { Pagination, PaginationContent, PaginationItem } from '@/components/ui/pagination'

// Pages are client state here, not URLs, so prev/next are buttons inside the registry's
// pagination structure rather than PaginationLink anchors.
export function Pager({
  page,
  pages,
  onPage,
}: {
  page: number
  pages: number
  onPage: (page: number) => void
}) {
  const t = useTranslations('app.common')
  if (pages <= 1) return null
  return (
    <Pagination className="justify-end pt-4" aria-label={t('pagination')}>
      <PaginationContent className="gap-2 text-sm">
        <PaginationItem className="text-muted-foreground tabular-nums">
          {t('pageOf', { page, pages })}
        </PaginationItem>
        <PaginationItem>
          <Button
            variant="outline"
            size="icon-sm"
            aria-label={t('previous')}
            disabled={page <= 1}
            onClick={() => onPage(page - 1)}
          >
            <ChevronLeft />
          </Button>
        </PaginationItem>
        <PaginationItem>
          <Button
            variant="outline"
            size="icon-sm"
            aria-label={t('next')}
            disabled={page >= pages}
            onClick={() => onPage(page + 1)}
          >
            <ChevronRight />
          </Button>
        </PaginationItem>
      </PaginationContent>
    </Pagination>
  )
}
