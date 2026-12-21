import { useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, notFound, useNavigate } from '@tanstack/react-router'
import { Lock, Plus } from 'lucide-react'
import { type BaseSyntheticEvent, useCallback, useRef, useState } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { getAccountsSessionQueryKey, useAccountsOrgUsers } from '@/api/generated/accounts/accounts'
import { useSitesList } from '@/api/generated/sites/sites'
import type { OrgDetail } from '@/api/generated/model'
import {
  getOrgsDetailQueryKey,
  useOrgsChangeMeasurementYear,
  useOrgsDetail,
  useOrgsReplaceLogo,
  useOrgsUpdate,
} from '@/api/generated/orgs/orgs'
import { AuditExplorer } from '@/components/audit/explorer'
import { ExpandingSearch } from '@/components/expanding-search'
import { CountryStateFields } from '@/components/geo-fields'
import { LogoField } from '@/components/logo-field'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { SwapIcon } from '@/components/swap-icon'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import { OperationalDataTab } from '@/components/intensity/operational-data'
import { CreateOrgUserDialog, OrgUsersTable } from '@/components/org-users'
import type { Option } from '@/components/simple-select'
import { SitesPanel } from '@/components/sites/site-table'
import { canReadOrgAudit } from '@/lib/access'
import { parseAuditSearch } from '@/lib/audit'
import { errorMessage, showFieldErrors } from '@/lib/errors'
import { NO_LOGO_CHANGE } from '@/lib/logo'
import { pulse } from '@/lib/motion'
import { useFormatDate } from '@/lib/format'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'
import { useDebounced } from '@/lib/use-debounced'

// The old app's tab paths, so its links keep working.
const TABS = [
  'organization',
  'measurement-details',
  'operational-data',
  'sites-users',
  'activity-logs',
] as const
type Tab = (typeof TABS)[number]

// The users list is limited to these roles on the server (permissions.md, org users table).
const USER_LIST_ROLES = new Set(['org_admin', 'owner'])

function ActivityLogsTab() {
  const session = useSession()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  if (!canReadOrgAudit(session.user.role)) return null
  return (
    <AuditExplorer
      variant="org"
      search={search}
      onSearch={(next) => void navigate({ search: next })}
    />
  )
}

export const Route = createFileRoute('/_org/setting/$tab')({
  validateSearch: parseAuditSearch,
  beforeLoad: ({ params }) => {
    if (!TABS.includes(params.tab as Tab)) throw notFound()
  },
  component: SettingsPage,
})

function SettingsPage() {
  const t = useTranslations('app.orgSettings')
  const { tab } = Route.useParams()
  const session = useSession()
  // The activity log is for org admins and owners (audit D1). Everyone sees the sites; the
  // users list is for org admins and owners (permissions.md), so others see "List of Sites".
  const managesUsers = USER_LIST_ROLES.has(session.user.role)
  const tIntensity = useTranslations('intensity.operationalData')
  // Operational data is the org admin's (UpdateOrganization.tsx:76).
  const isOrgAdmin = session.user.role === 'org_admin'
  const tabs = TABS.filter(
    (name) =>
      (name !== 'activity-logs' || managesUsers) && (name !== 'operational-data' || isOrgAdmin),
  )
  return (
    <>
      <PageHeader title={t('title')} />
      {/* Each tab is its own route, so the triggers render links and the panel is the route. */}
      <Tabs value={tab} className="mb-6">
        <TabsList aria-label={t('title')} className="max-w-full justify-start overflow-x-auto">
          {tabs.map((name) => (
            <TabsTrigger
              key={name}
              value={name}
              nativeButton={false}
              render={<Link to="/setting/$tab" params={{ tab: name }} />}
              className="px-3"
            >
              {name === 'operational-data'
                ? tIntensity('tab')
                : name === 'sites-users' && !managesUsers
                  ? t('listOfSites')
                  : t(`tabs.${name}`)}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {tab === 'organization' && <OrganizationTab />}
      {tab === 'measurement-details' && <MeasurementTab />}
      {tab === 'sites-users' && <SitesUsersTab />}
      {tab === 'operational-data' && isOrgAdmin && <OperationalDataTab />}
      {tab === 'activity-logs' && <ActivityLogsTab />}
    </>
  )
}

function useOrg() {
  const session = useSession()
  const orgId = session.org?.id ?? ''
  return { orgId, detail: useOrgsDetail(orgId, { query: { enabled: !!orgId } }) }
}

const PROFILE_FIELDS = [
  'companyName',
  'address',
  'country',
  'state',
  'city',
  'zipCode',
  'website',
  'sector',
  'subSector',
  'industry',
  'employee',
  'about',
] as const
type ProfileValues = Record<(typeof PROFILE_FIELDS)[number], string>

function OrganizationTab() {
  const { detail } = useOrg()
  if (!detail.data) return <FormSkeleton />
  return <OrganizationForm org={detail.data} canEdit={detail.data.canEdit} />
}

function OrganizationForm({ org, canEdit }: { org: OrgDetail; canEdit: boolean }) {
  const t = useTranslations('app')
  const queryClient = useQueryClient()
  const update = useOrgsUpdate()
  const replaceLogo = useOrgsReplaceLogo()
  const formatDate = useFormatDate()
  const form = useForm<ProfileValues>({
    values: Object.fromEntries(PROFILE_FIELDS.map((f) => [f, org[f]])) as ProfileValues,
  })
  const { errors, isSubmitting, isDirty } = form.formState
  const [country, state] = useWatch({ control: form.control, name: ['country', 'state'] })
  const saveButton = useRef<HTMLButtonElement>(null)
  const [logo, setLogo] = useState(NO_LOGO_CHANGE)
  const [checkingLogo, setCheckingLogo] = useState(false)
  const onCheckingLogo = useCallback((on: boolean) => setCheckingLogo(on), [])

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async (values) => {
      const refresh = async () => {
        await queryClient.invalidateQueries({ queryKey: getOrgsDetailQueryKey(org.id) })
        await queryClient.invalidateQueries({ queryKey: getAccountsSessionQueryKey() })
      }
      // The logo saves first, through its own route; the details only when one changed
      // (UpdateOrganization.tsx:237-247).
      if (logo.file) {
        try {
          await replaceLogo.mutateAsync({ data: { file: logo.file } })
          setLogo(NO_LOGO_CHANGE)
          toast.success(t('logo.saved'))
        } catch (error) {
          toast.error(errorMessage(error, t('common.somethingWrong')))
          return
        }
        if (!isDirty) {
          pulse(saveButton.current)
          await refresh()
          return
        }
      }
      try {
        const payload = {
          ...values,
          id: org.id,
          measurementYear: org.measurementYear,
          scope3Selection: org.scope3Selection,
          expiryDate: org.expiryDate,
        }
        await update.mutateAsync({ data: { payload: JSON.stringify(payload) } })
        await refresh()
        toast.success(t('orgSettings.updated'))
        pulse(saveButton.current)
      } catch (error) {
        // A logo saved just before still shows when the details are refused.
        if (logo.file)
          await queryClient.invalidateQueries({ queryKey: getOrgsDetailQueryKey(org.id) })
        if (showFieldErrors(error, form.setError, PROFILE_FIELDS)) {
          toast.error(t('orgSettings.fieldsRequired'))
        } else {
          toast.error(errorMessage(error, t('common.somethingWrong')))
        }
      }
    })(event)

  const field = (name: (typeof PROFILE_FIELDS)[number], wide = false) => (
    <Field key={name} data-invalid={!!errors[name]} className={wide ? 'sm:col-span-2' : ''}>
      <FieldLabel htmlFor={`org-${name}`}>{t(`orgFields.${name}`)}</FieldLabel>
      {name === 'about' ? (
        <Textarea id={`org-${name}`} rows={3} readOnly={!canEdit} {...form.register(name)} />
      ) : (
        <Input
          id={`org-${name}`}
          readOnly={!canEdit}
          aria-invalid={!!errors[name]}
          {...form.register(name)}
        />
      )}
      <FieldError errors={[errors[name]]} />
    </Field>
  )

  return (
    <Card className="max-w-4xl animate-reveal">
      <CardContent>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => void submit(e)} noValidate>
          <ReadOnly label={t('orgFields.orgCode')} value={org.orgCode} />
          <ReadOnly label={t('orgFields.expiryDate')} value={formatDate(org.expiryDate)} />
          {field('companyName')}
          {field('website')}
          {field('address', true)}
          <CountryStateFields
            idPrefix="org"
            labels={{ country: t('orgFields.country'), state: t('orgFields.state') }}
            country={country}
            state={state}
            onChange={(name, value) => form.setValue(name, value, { shouldDirty: true })}
            errors={errors}
            disabled={!canEdit}
          />
          {field('city')}
          {field('zipCode')}
          {field('sector')}
          {field('subSector')}
          {field('industry')}
          {field('employee')}
          {field('about', true)}
          {org.canReplaceLogo ? (
            <div className="sm:col-span-2">
              <LogoField
                id="org-logo"
                label={t('logo.label')}
                currentUrl={org.logoUrl ?? null}
                value={logo}
                onChange={setLogo}
                onChecking={onCheckingLogo}
              />
            </div>
          ) : (
            org.logoUrl && (
              <div className="grid gap-1.5 sm:col-span-2">
                <span className="text-sm font-medium">{t('logo.label')}</span>
                <img
                  src={org.logoUrl}
                  alt={t('logo.label')}
                  className="max-h-24 max-w-xs object-contain"
                />
              </div>
            )
          )}
          {(canEdit || org.canReplaceLogo) && (
            <div className="sm:col-span-2">
              <Button
                ref={saveButton}
                type="submit"
                disabled={checkingLogo || (!isDirty && !logo.file)}
                pending={isSubmitting}
              >
                {isSubmitting ? t('common.saving') : t('common.save')}
              </Button>
            </div>
          )}
        </form>
      </CardContent>
    </Card>
  )
}

function ReadOnly({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid gap-1.5">
      <span className="text-sm font-medium">{label}</span>
      <span className="flex h-8 items-center text-sm text-muted-foreground tabular-nums">
        {value}
      </span>
    </div>
  )
}

function FieldSkeleton({ className, tall = false }: { className?: string; tall?: boolean }) {
  return (
    <div className={cn('grid gap-2', className)}>
      <Skeleton className="h-4 w-24" />
      <Skeleton className={tall ? 'h-18 w-full' : 'h-8 w-full'} />
    </div>
  )
}

/** The organization form's grid: read-only pair, fields, the wide address and about, save. */
function FormSkeleton() {
  return (
    <Card className="max-w-4xl">
      <CardContent className="grid gap-4 sm:grid-cols-2">
        {Array.from({ length: 4 }, (_, i) => (
          <FieldSkeleton key={i} />
        ))}
        <FieldSkeleton className="sm:col-span-2" />
        {Array.from({ length: 8 }, (_, i) => (
          <FieldSkeleton key={`b${i}`} />
        ))}
        <FieldSkeleton className="sm:col-span-2" tall />
        <Skeleton className="h-8 w-16" />
      </CardContent>
    </Card>
  )
}

function MeasurementSkeleton() {
  return (
    <Card className="max-w-md">
      <CardContent className="grid gap-4">
        <FieldSkeleton />
        <Skeleton className="h-8 w-16" />
      </CardContent>
    </Card>
  )
}

const MEASUREMENT_YEARS = ['Calendar Year', 'Financial Year'] as const

function MeasurementTab() {
  const t = useTranslations('app')
  const session = useSession()
  const queryClient = useQueryClient()
  const { orgId, detail } = useOrg()
  const change = useOrgsChangeMeasurementYear()
  const canEdit = session.user.role === 'org_admin'
  const form = useForm<{ measurementYear: string }>({
    values: { measurementYear: detail.data?.measurementYear ?? '' },
  })
  const { errors, isSubmitting } = form.formState
  const saveButton = useRef<HTMLButtonElement>(null)
  if (!detail.data) return <MeasurementSkeleton />

  const options = [
    { value: MEASUREMENT_YEARS[0], label: t('orgSettings.calendarYear') },
    { value: MEASUREMENT_YEARS[1], label: t('orgSettings.financialYear') },
  ]

  const submit = (event: BaseSyntheticEvent) =>
    form.handleSubmit(async (values) => {
      try {
        const { result } = await change.mutateAsync({ data: values })
        toast.success(
          result.changed
            ? t('orgSettings.measurementUpdated')
            : t('orgSettings.measurementUnchanged'),
        )
        pulse(saveButton.current)
        await queryClient.invalidateQueries({ queryKey: getOrgsDetailQueryKey(orgId) })
        await queryClient.invalidateQueries({ queryKey: getAccountsSessionQueryKey() })
      } catch (error) {
        if (!showFieldErrors(error, form.setError, ['measurementYear'])) {
          toast.error(errorMessage(error, t('common.somethingWrong')))
        }
      }
    })(event)

  return (
    <Card className="max-w-md animate-reveal">
      <CardContent>
        <form className="grid gap-4" onSubmit={(e) => void submit(e)} noValidate>
          <Field data-invalid={!!errors.measurementYear}>
            <FieldLabel htmlFor="measurement-year">{t('orgSettings.measurementYear')}</FieldLabel>
            <Controller
              control={form.control}
              name="measurementYear"
              render={({ field }) => (
                <SimpleSelect
                  id="measurement-year"
                  value={field.value}
                  onChange={field.onChange}
                  options={options}
                  disabled={!canEdit}
                  invalid={!!errors.measurementYear}
                />
              )}
            />
            <FieldError errors={[errors.measurementYear]} />
          </Field>
          {canEdit && (
            <Button ref={saveButton} type="submit" pending={isSubmitting} className="w-fit">
              {isSubmitting ? t('common.saving') : t('common.save')}
            </Button>
          )}
        </form>
      </CardContent>
    </Card>
  )
}

function SitesUsersTab() {
  const t = useTranslations('app')
  const session = useSession()
  const sites = useSitesList({ include_locked: true })
  const canEdit = sites.data?.canEdit ?? false
  const siteOptions = (sites.data?.items ?? []).map((site) => ({
    value: site.id,
    label: site.name,
  }))
  return (
    <div className="grid gap-10">
      <SitesPanel
        rows={sites.data?.items}
        liveCount={sites.data?.liveCount ?? 0}
        siteLimit={sites.data?.siteLimit ?? null}
        loading={sites.isPending}
        error={sites.isError}
        org={{ id: session.org?.id ?? '', code: session.org?.orgCode ?? '' }}
        can={{ create: canEdit, edit: canEdit, delete: canEdit, lock: false }}
      />
      {USER_LIST_ROLES.has(session.user.role) && (
        <section className="grid gap-4">
          <h2 className="text-base font-medium">{t('users.title')}</h2>
          <UsersSection sites={siteOptions} />
        </section>
      )}
    </div>
  )
}

function UsersSection({ sites }: { sites: Option[] }) {
  const t = useTranslations('app')
  const session = useSession()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [creating, setCreating] = useState(false)
  const query = useDebounced(search)
  const users = useAccountsOrgUsers({ search: query, page, pageSize: '25' })
  const canManage = session.user.role === 'org_admin'
  const limit = users.data?.userLimit ?? null
  const count = users.data?.usersCount ?? 0
  const atLimit = limit !== null && count >= limit

  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <ExpandingSearch
          label={t('users.searchLabel')}
          placeholder={t('common.search')}
          value={search}
          onChange={(value) => {
            setSearch(value)
            setPage(1)
          }}
        />
        <Badge
          variant={atLimit ? 'destructive' : 'secondary'}
          className="h-7 px-3 text-sm font-normal tabular-nums"
        >
          {t('users.count', { total: count, limit: limit ?? t('common.unlimited') })}
        </Badge>
        <div className="flex-1" />
        {canManage && (
          <Button onClick={() => (atLimit ? toast.error(t('users.upgrade')) : setCreating(true))}>
            <SwapIcon
              showOn={atLimit}
              on={<Lock data-icon="inline-start" />}
              off={<Plus data-icon="inline-start" />}
            />
            {t('users.create')}
          </Button>
        )}
      </div>
      <OrgUsersTable
        rows={users.data?.items}
        loading={users.isPending}
        error={users.isError}
        sites={sites}
        canManage={canManage}
      />
      <Pager page={page} pages={users.data?.totalPages ?? 1} onPage={setPage} />
      {canManage && (
        <CreateOrgUserDialog open={creating} onOpenChange={setCreating} sites={sites} />
      )}
    </>
  )
}
