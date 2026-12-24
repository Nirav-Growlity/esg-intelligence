import { SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { useCustomer } from '@/components/admin/customer-context'
import { FeatureAccess } from '@/components/admin/feature-access'
import { OrgBlockSection } from '@/components/admin/org-block'
import { PageSection } from '@/components/admin/page-section'
import { SearchField } from '@/components/admin/search-field'
import { Button } from '@/components/ui/button'
import { readsFeatures } from '@/lib/admin/customers'
import { useSession } from '@/lib/session'

/** A customer's plan and limits, and what the plan opens. Features are set by hand on a Custom
 * plan only; on any other plan they are the plan's own. */
export function CustomerPlan() {
  const t = useTranslations('admin.customer')
  const { draft, canEdit, waiting, edit } = useCustomer()
  const grants = useSession().staff?.grants ?? []
  const [query, setQuery] = useState('')
  const changes = canEdit && !waiting
  return (
    <div className="grid animate-reveal gap-8">
      <OrgBlockSection block="subscription" />
      {readsFeatures(grants) && (
        <PageSection
          title={t('featureAccess')}
          actions={
            <>
              <SearchField
                className="sm:w-56"
                label={t('features.search')}
                value={query}
                onChange={setQuery}
              />
              {changes && !draft.features.editable && (
                <Button
                  variant="outline"
                  onClick={() => {
                    draft.set({ subscription: 'custom' })
                    edit('subscription')
                  }}
                >
                  <SlidersHorizontal data-icon="inline-start" />
                  {t('features.switchToCustom')}
                </Button>
              )}
            </>
          }
        >
          <FeatureAccess
            features={draft.features}
            editable={changes && draft.features.editable}
            query={query}
            onPick={draft.pick}
          />
        </PageSection>
      )}
    </div>
  )
}
