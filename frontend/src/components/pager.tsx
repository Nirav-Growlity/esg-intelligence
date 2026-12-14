import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'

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
    <nav className="flex items-center justify-end gap-2 pt-4 text-sm" aria-label={t('pagination')}>
      <span className="text-muted-foreground tabular-nums">{t('pageOf', { page, pages })}</span>
      <Button
        variant="outline"
        size="icon-sm"
        aria-label={t('previous')}
        disabled={page <= 1}
        onClick={() => onPage(page - 1)}
      >
        <ChevronLeft />
      </Button>
      <Button
        variant="outline"
        size="icon-sm"
        aria-label={t('next')}
        disabled={page >= pages}
        onClick={() => onPage(page + 1)}
      >
        <ChevronRight />
      </Button>
    </nav>
  )
}
