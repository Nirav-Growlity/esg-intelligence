import { Link, useBlocker, useNavigate } from '@tanstack/react-router'
import { Check } from 'lucide-react'
import { type ReactNode, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { useOrgsCreate } from '@/api/generated/orgs/orgs'
import { FeatureAccess } from '@/components/admin/feature-access'
import { LeaveDialog } from '@/components/admin/leave-dialog'
import { OrgBlockFields } from '@/components/admin/org-fields'
import { PageBar } from '@/components/admin/page-bar'
import { PageSection } from '@/components/admin/page-section'
import { useOrgDraft } from '@/components/admin/use-org-draft'
import { LogoField } from '@/components/logo-field'
import { PageHeader } from '@/components/page-header'
import { Button, buttonVariants } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { usePlanLabel } from '@/lib/admin/labels'
import {
  ADMIN_FIELDS,
  type AdminField,
  CREATE_SECTIONS,
  createPayload,
  type CreateSection,
  missingIn,
  NO_ADMIN,
} from '@/lib/admin/org-create'
import { initialValues, ORG_BLOCKS, type OrgField } from '@/lib/admin/org-edits'
import { errorMessage, focusField } from '@/lib/errors'
import { mailFailed } from '@/lib/mail'
import { reducedMotion } from '@/lib/motion'
import { useRefreshUsers } from '@/lib/users'

const NEW = initialValues()
const NO_CHANGES: [] = []
const INPUT_TYPES: Partial<Record<AdminField, string>> = { adminEmail: 'email', adminMobile: 'tel' }
// In the order of the page, so the first refused one is the first the person comes across.
const FIELDS: readonly (OrgField | AdminField)[] = [
  ...ORG_BLOCKS.company,
  ...ORG_BLOCKS.address,
  ...ORG_BLOCKS.subscription,
  ...ADMIN_FIELDS,
]
const isAdminField = (field: OrgField | AdminField): field is AdminField =>
  (ADMIN_FIELDS as readonly string[]).includes(field)

const sectionId = (section: CreateSection) => `new-org-${section}`

/** A new organization with its plan, features and first admin, on one page with an index that
 * says what is still to fill in. */
export function CreateOrg() {
  const t = useTranslations('admin.organizations')
  const tn = useTranslations('admin.customer')
  const ta = useTranslations('app')
  const planLabel = usePlanLabel()
  const navigate = useNavigate()
  const refresh = useRefreshUsers()
  const create = useOrgsCreate()
  const draft = useOrgDraft(NEW)
  const [admin, setAdmin] = useState(NO_ADMIN)
  const [adminErrors, setAdminErrors] = useState<Partial<Record<AdminField, string>>>({})
  const [checkingLogo, setCheckingLogo] = useState(false)
  // Set once the organization exists, so opening it asks nothing.
  const created = useRef(false)

  const { values, features } = draft
  const missing = missingIn(values, admin)
  const left = Object.values(missing).reduce((sum, fields) => sum + fields.length, 0)
  const dirty = draft.count > 0 || ADMIN_FIELDS.some((field) => admin[field] !== '')

  const blocker = useBlocker({
    shouldBlockFn: ({ current, next }) =>
      dirty && !created.current && next.pathname !== current.pathname && next.pathname !== '/login',
    enableBeforeUnload: () => dirty && !created.current,
    withResolver: true,
  })

  const submit = async () => {
    try {
      const saved = await create.mutateAsync({
        data: {
          payload: JSON.stringify(createPayload(values, admin, features.states)),
          file: draft.logo.file ?? undefined,
        },
      })
      if (mailFailed(saved)) toast.warning(t('createdMailFailed'))
      else toast.success(t('created'))
      created.current = true
      await refresh()
      await (saved.result.id
        ? navigate({ to: '/admin/organization/$orgId', params: { orgId: saved.result.id } })
        : navigate({ to: '/admin/organization' }))
    } catch (error) {
      const refused = error instanceof ApiError ? error.fieldErrors : {}
      const first = FIELDS.find((field) => refused[field])
      if (!first && !refused.logo) {
        toast.error(errorMessage(error, ta('common.somethingWrong')))
        return
      }
      const fields = FIELDS.filter((field) => refused[field])
      draft.refuse(
        Object.fromEntries(
          fields
            .filter((field) => !isAdminField(field))
            .map((field) => [field, { message: refused[field] }]),
        ),
        refused.logo,
      )
      setAdminErrors(
        Object.fromEntries(fields.filter(isAdminField).map((field) => [field, refused[field]])),
      )
      if (!first) {
        show('logo')
        toast.error(refused.logo)
        return
      }
      focusField('org', first)
      const empty = (isAdminField(first) ? admin[first] : values[first]) === ''
      toast.error(empty ? ta('orgSettings.fieldsRequired') : refused[first])
    }
  }

  const titles: Record<CreateSection, string> = {
    company: tn('blocks.company'),
    address: tn('blocks.address'),
    logo: tn('blocks.logo'),
    subscription: tn('blocks.subscription'),
    features: t('sections.features'),
    admin: t('sections.admin'),
  }
  const parts: Record<CreateSection, ReactNode> = {
    company: <OrgBlockFields block="company" draft={draft} creating />,
    address: <OrgBlockFields block="address" draft={draft} creating />,
    logo: (
      <div className="grid gap-1.5">
        <LogoField
          id="org-logo"
          label={ta('logo.optionalLabel')}
          currentUrl={null}
          value={draft.logo}
          onChange={draft.pickLogo}
          onChecking={setCheckingLogo}
        />
        {draft.logoError && (
          <p role="alert" className="text-sm text-destructive">
            {draft.logoError}
          </p>
        )}
      </div>
    ),
    subscription: <OrgBlockFields block="subscription" draft={draft} creating />,
    features: (
      <FeatureAccess
        // Nothing is saved yet, so no feature reads as changed.
        features={{ ...features, changes: NO_CHANGES }}
        editable={features.editable}
        query=""
        onPick={draft.pick}
      />
    ),
    admin: (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {ADMIN_FIELDS.map((field) => (
          <Field key={field} data-invalid={!!adminErrors[field]}>
            <FieldLabel htmlFor={`org-${field}`}>{ta(`orgFields.${field}`)}</FieldLabel>
            <Input
              id={`org-${field}`}
              type={INPUT_TYPES[field] ?? 'text'}
              autoComplete="off"
              value={admin[field]}
              aria-invalid={!!adminErrors[field]}
              onChange={(event) => {
                setAdmin({ ...admin, [field]: event.target.value })
                setAdminErrors({ ...adminErrors, [field]: undefined })
              }}
            />
            {adminErrors[field] && <FieldError>{adminErrors[field]}</FieldError>}
          </Field>
        ))}
      </div>
    ),
  }

  return (
    <>
      <PageHeader title={t('createTitle')} />
      <form
        id="create-org"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
        className="grid animate-reveal gap-x-8 pb-8 lg:grid-cols-[13rem_minmax(0,1fr)]"
      >
        <nav
          aria-label={t('index')}
          className="sticky top-20 hidden content-start gap-px self-start lg:grid"
        >
          {CREATE_SECTIONS.map((section) => (
            <button
              key={section}
              type="button"
              onClick={() => show(section)}
              className="flex min-h-8 items-center gap-2 rounded-md px-2 text-left text-sm text-muted-foreground transition-colors outline-none hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <span className="flex-1">{titles[section]}</span>
              <SectionState missing={missing[section]?.length} />
            </button>
          ))}
        </nav>
        <div className="grid min-w-0 gap-8">
          {CREATE_SECTIONS.map((section) => (
            <div key={section} id={sectionId(section)} className="min-w-0 scroll-mt-20">
              <PageSection
                title={titles[section]}
                actions={
                  section === 'features' &&
                  values.subscription && (
                    <span className="text-sm text-muted-foreground">
                      {planLabel(values.subscription)}
                    </span>
                  )
                }
              >
                {section === 'features' ? (
                  parts.features
                ) : (
                  <div className="rounded-xl border bg-card p-4">{parts[section]}</div>
                )}
              </PageSection>
            </div>
          ))}
        </div>
      </form>
      <PageBar label={t('createTitle')}>
        <p
          className="mr-auto basis-full text-sm font-medium tabular-nums sm:basis-auto"
          aria-live="polite"
        >
          {left ? t('requiredLeft', { count: left }) : t('readyToCreate')}
        </p>
        <Link
          to="/admin/organization"
          className={buttonVariants({ variant: 'ghost', className: 'grow sm:grow-0' })}
        >
          {ta('common.cancel')}
        </Link>
        <Button
          type="submit"
          form="create-org"
          className="grow sm:grow-0"
          disabled={checkingLogo || !features.ready}
          pending={create.isPending}
        >
          {create.isPending ? ta('common.saving') : t('create')}
        </Button>
      </PageBar>
      <LeaveDialog
        open={blocker.status === 'blocked'}
        body={t('leaveBody')}
        onStay={() => blocker.reset?.()}
        onLeave={() => blocker.proceed?.()}
      />
    </>
  )
}

function show(section: CreateSection) {
  document
    .getElementById(sectionId(section))
    ?.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' })
}

function SectionState({ missing }: { missing: number | undefined }) {
  const t = useTranslations('admin.organizations')
  if (missing === undefined) return null
  if (missing)
    return <span className="text-xs tabular-nums">{t('required', { count: missing })}</span>
  return <Check role="img" aria-label={t('complete')} className="size-4 text-success" />
}
