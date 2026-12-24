import { Pencil } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslations } from 'use-intl'

import { useCustomer, type EditBlock } from '@/components/admin/customer-context'
import { Facts } from '@/components/admin/facts'
import { WaitingBadge } from '@/components/admin/org-badges'
import { OrgBlockFields } from '@/components/admin/org-fields'
import { PageSection } from '@/components/admin/page-section'
import { useOrgFacts } from '@/components/admin/use-org-facts'
import { LogoField } from '@/components/logo-field'
import { Button } from '@/components/ui/button'
import { ORG_BLOCKS, type OrgBlock } from '@/lib/admin/org-edits'
import { focusField } from '@/lib/errors'

/** One block of an organization: read first, turned into fields in place by Edit. */
export function OrgBlockSection({ block }: { block: OrgBlock }) {
  const t = useTranslations('admin.customer.blocks')
  const { draft, open, focus, focused } = useCustomer()
  const facts = useOrgFacts(ORG_BLOCKS[block])
  const editing = open.has(block)
  const aimed = focus && editing && (ORG_BLOCKS[block] as readonly string[]).includes(focus)
  useEffect(() => {
    if (!aimed) return
    focusField('org', focus)
    focused()
  })
  return (
    <PageSection title={t(block)} actions={<EditButton block={block} />}>
      <div className="rounded-xl border bg-card p-4">
        {editing ? (
          <OrgBlockFields block={block} draft={draft} />
        ) : (
          <Facts items={facts} layout="grid" />
        )}
      </div>
    </PageSection>
  )
}

export function LogoSection() {
  const t = useTranslations('admin.customer')
  const tl = useTranslations('app.logo')
  const { org, draft, open, onCheckingLogo } = useCustomer()
  return (
    <PageSection title={t('blocks.logo')} actions={<EditButton block="logo" />}>
      <div className="rounded-xl border bg-card p-4">
        {open.has('logo') ? (
          <div className="grid gap-1.5">
            <LogoField
              id="org-logo"
              label={tl('optionalLabel')}
              currentUrl={org.logoUrl}
              value={draft.logo}
              onChange={draft.pickLogo}
              onChecking={onCheckingLogo}
              canRemove
            />
            {draft.logoError && (
              <p role="alert" className="text-sm text-destructive">
                {draft.logoError}
              </p>
            )}
          </div>
        ) : org.logoUrl ? (
          <img
            src={org.logoUrl}
            alt={tl('label')}
            className="h-16 max-w-44 rounded-lg border bg-white object-contain p-2"
          />
        ) : (
          <p className="text-sm text-muted-foreground">{t('noLogo')}</p>
        )}
      </div>
    </PageSection>
  )
}

/** Edit, or why it can't be edited now: a held change has to be decided first. */
export function EditButton({ block, onEdit }: { block: EditBlock; onEdit?: () => void }) {
  const t = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const { canEdit, waiting, open, edit } = useCustomer()
  if (!canEdit || open.has(block)) return null
  if (waiting) return <WaitingBadge />
  return (
    <Button
      variant="outline"
      size="sm"
      aria-label={t('editBlock', { block: t(`blocks.${block}`) })}
      onClick={() => {
        edit(block)
        onEdit?.()
      }}
    >
      <Pencil data-icon="inline-start" />
      {tc('edit')}
    </Button>
  )
}
