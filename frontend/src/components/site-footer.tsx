import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/errors'

type Document = 'privacy' | 'terms'
type Block = { heading: string } | { subheading: string } | { text: string } | { list: string[] }

// The current app's texts (src/content/legal), a file per language, fetched when one is opened.
const TEXTS = import.meta.glob<Block[]>('@/content/legal/*/*.json', { import: 'default' })

const SOCIAL = [
  {
    name: 'X',
    href: 'https://x.com/GrowlityI',
    path: 'M22.6498 10.4859C22.6612 10.6828 22.6612 10.8797 22.6612 11.0766C22.6612 17.0812 18.9493 24 12.165 24C10.0749 24 8.13326 23.2547 6.5 21.961C6.79697 22.0031 7.08247 22.0172 7.39086 22.0172C9.11546 22.0172 10.7031 21.3 11.9708 20.0766C10.349 20.0344 8.98985 18.7266 8.52156 16.9266C8.75001 16.9687 8.97842 16.9969 9.21829 16.9969C9.5495 16.9969 9.88074 16.9406 10.1891 16.8422C8.49875 16.4203 7.23094 14.5922 7.23094 12.3844V12.3281C7.72204 12.6656 8.29315 12.8766 8.89844 12.9047C7.90478 12.089 7.25379 10.6969 7.25379 9.12184C7.25379 8.27811 7.4365 7.50467 7.75631 6.82967C9.57232 9.58591 12.302 11.3859 15.3629 11.5828C15.3058 11.2453 15.2716 10.8938 15.2716 10.5422C15.2716 8.03904 16.9162 6 18.9607 6C20.0228 6 20.9822 6.54844 21.6561 7.43437C22.4898 7.23751 23.2893 6.8578 23.9975 6.3375C23.7233 7.39221 23.1409 8.27815 22.3756 8.84061C23.118 8.74222 23.8376 8.48904 24.5 8.13752C23.9975 9.03748 23.3693 9.83901 22.6498 10.4859Z',
  },
  {
    name: 'YouTube',
    href: 'https://www.youtube.com/channel/UCMrTcHGXyLnCUHkhS5aG9ag',
    path: 'M23.235 10.1925C22.7467 9.324 22.2169 9.16425 21.138 9.1035C20.0603 9.03038 17.3501 9 15.0022 9C12.6499 9 9.93862 9.03038 8.862 9.10238C7.78537 9.16425 7.25437 9.32287 6.76162 10.1925C6.25875 11.0599 6 12.5539 6 15.1841V15.1931C6 17.8121 6.25875 19.3174 6.76162 20.1757C7.25437 21.0443 7.78425 21.2018 8.86087 21.2749C9.93863 21.3379 12.6499 21.375 15.0022 21.375C17.3501 21.375 20.0602 21.3379 21.1391 21.276C22.218 21.2029 22.7479 21.0454 23.2361 20.1769C23.7435 19.3185 24 17.8132 24 15.1942V15.1853C24 12.5539 23.7435 11.0599 23.235 10.1925ZM12.75 18.5625V11.8125L18.375 15.1875L12.75 18.5625Z',
  },
  {
    name: 'Facebook',
    href: 'https://www.facebook.com/growlityinc/',
    path: 'M24 15.0548C24 10.0527 19.9718 6 15 6C10.0282 6 6 10.0527 6 15.0548C6 19.5741 9.29117 23.3202 13.5938 24V17.6723H11.3075V15.0548H13.5938V13.0598C13.5938 10.7906 14.9365 9.5372 16.9931 9.5372C17.978 9.5372 19.0079 9.71391 19.0079 9.71391V11.9411H17.8727C16.755 11.9411 16.4062 12.6392 16.4062 13.3552V15.0548H18.9023L18.5031 17.6723H16.4062V24C20.7088 23.3202 24 19.5741 24 15.0548Z',
  },
  {
    name: 'LinkedIn',
    href: 'https://in.linkedin.com/company/growlity-inc',
    path: 'M14.9997 6C10.0295 6 5.99994 10.0295 5.99994 14.9998C5.99994 19.9702 10.0293 23.9998 14.9997 23.9998C19.9703 23.9998 23.9999 19.9702 23.9999 14.9998C23.9998 10.0295 19.9703 6 14.9997 6ZM11.2652 10.0591C11.8774 10.0591 12.374 10.5119 12.374 11.0706C12.374 11.6293 11.8774 12.0821 11.2652 12.0821C10.6527 12.0821 10.1565 11.6293 10.1565 11.0706C10.1565 10.5119 10.6527 10.0591 11.2652 10.0591ZM12.3824 18.7106H10.1916V12.994H12.3824V18.7106ZM19.8268 18.7106H17.6254V15.5671C17.6254 15.2083 17.5588 14.9543 17.4261 14.8052C17.2932 14.6565 17.1066 14.5818 16.8665 14.5818C16.6008 14.5818 16.3853 14.6823 16.2204 14.8834C16.0553 15.0844 15.9729 15.445 15.9729 15.9654V18.7106H13.782V12.994H15.822V13.9251C16.1268 13.5449 16.4356 13.273 16.7477 13.1096C17.0599 12.9464 17.4401 12.8649 17.8887 12.8649C18.4953 12.8649 18.9698 13.0451 19.3126 13.4058C19.6551 13.7664 19.8266 14.3235 19.8266 15.0771L19.8268 18.7106Z',
  },
]

/** The site footer (Footer.tsx): copyright, the two legal texts and Growlity's social pages. */
export function SiteFooter() {
  const t = useTranslations('app.footer')
  const [open, setOpen] = useState(false)
  // Kept while the dialog closes, so its text doesn't vanish first.
  const [document, setDocument] = useState<Document>('privacy')
  const show = (next: Document) => () => {
    setDocument(next)
    setOpen(true)
  }
  return (
    <footer className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t px-4 py-2 text-xs text-muted-foreground md:px-6 lg:px-8">
      <p className="mr-auto">{t('copyright', { year: String(new Date().getFullYear()) })}</p>
      <div className="flex">
        <Button variant="ghost" size="sm" className="font-normal" onClick={show('privacy')}>
          {t('privacy')}
        </Button>
        <Button variant="ghost" size="sm" className="font-normal" onClick={show('terms')}>
          {t('terms')}
        </Button>
      </div>
      <div className="-mr-2 flex">
        {SOCIAL.map((page) => (
          <a
            key={page.name}
            href={page.href}
            target="_blank"
            rel="noreferrer"
            aria-label={page.name}
            title={page.name}
            className="grid size-8 place-items-center rounded-md transition-colors outline-none hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <svg viewBox="5 5 20 20" className="size-4" fill="currentColor" aria-hidden>
              <path fillRule="evenodd" d={page.path} />
            </svg>
          </a>
        ))}
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[85svh] grid-rows-[auto_minmax(0,1fr)] sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>{t(document)}</DialogTitle>
          </DialogHeader>
          <LegalText document={document} />
        </DialogContent>
      </Dialog>
    </footer>
  )
}

function LegalText({ document }: { document: Document }) {
  const locale = useLocale()
  const t = useTranslations('app.footer')
  const tc = useTranslations('app.common')
  const text = useQuery({
    queryKey: ['legal', document, locale],
    queryFn: () => TEXTS[`/src/content/legal/${document}/${locale}.json`](),
    staleTime: Infinity,
  })
  return (
    <div
      tabIndex={0}
      role="region"
      aria-label={t(document)}
      className="grid gap-3 overflow-y-auto pr-3 leading-relaxed text-pretty text-muted-foreground outline-none"
    >
      {text.isPending &&
        Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-16 w-full" />)}
      {text.isError && (
        <p className="text-destructive">{errorMessage(text.error, tc('loadFailed'))}</p>
      )}
      {text.data?.map((block, i) => (
        <LegalBlock key={i} block={block} />
      ))}
    </div>
  )
}

function LegalBlock({ block }: { block: Block }) {
  if ('heading' in block) {
    return <h3 className="mt-3 text-base font-medium text-foreground">{block.heading}</h3>
  }
  if ('subheading' in block) {
    return <p className="font-medium text-foreground">{block.subheading}</p>
  }
  if ('list' in block) {
    return (
      <ul className="grid list-disc gap-1 pl-5">
        {block.list.map((item, i) => (
          <li key={i}>
            <Emphasis text={item} />
          </li>
        ))}
      </ul>
    )
  }
  return (
    <p>
      <Emphasis text={block.text} />
    </p>
  )
}

/** `**words**` in the files are the old texts' bold lead-ins. */
function Emphasis({ text }: { text: string }) {
  return text.split('**').map((part, i) =>
    i % 2 ? (
      <strong key={i} className="font-medium text-foreground">
        {part}
      </strong>
    ) : (
      part
    ),
  )
}
