import { keepPreviousData } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { SlidersHorizontal } from 'lucide-react'
import { useMemo } from 'react'
import { useTranslations } from 'use-intl'

import { useIntensityEnergyAnalytics } from '@/api/generated/intensity/intensity'
import type { EnergyAnalyticsOut } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { useChartTheme } from '@/components/charts/theme'
import { Figure, SplitBar } from '@/components/dashboard/kpi-cards'
import { SiteShell } from '@/components/ghg/site-shell'
import { PageHeader } from '@/components/page-header'
import { PeriodPicker } from '@/components/period-picker'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { donutOption, sankeyOption, withAlpha } from '@/lib/dashboard/charts'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { energyFlow, hasEnergy } from '@/lib/ghg/energy'
import { FIRST_ENTRY_YEAR } from '@/lib/ghg/place'
import { ENERGY_ROUTE, type EntryMonth } from '@/lib/ghg/summary'
import { cn } from '@/lib/utils'

import { BlockSkeleton, SummaryError } from './states'

/** One site's energy for a month (ADR 0036): today's Energy Analytics. */
export function EnergyAnalyticsPage({ siteId, month, year }: { siteId: string } & EntryMonth) {
  const t = useTranslations('summary.energy')
  const cv = useTranslations('intensity.cv')
  const navigate = useNavigate()
  const query = useIntensityEnergyAnalytics(
    { siteId, month, year },
    { query: { placeholderData: keepPreviousData } },
  )
  const data = query.data
  return (
    <SiteShell place={{ siteId, page: { kind: 'energy' }, month, year }} name={t('title')}>
      <div>
        <PageHeader
          title={t('title')}
          actions={
            <>
              <PeriodPicker
                month={String(month)}
                year={String(year)}
                firstYear={FIRST_ENTRY_YEAR}
                onChange={(next) =>
                  void navigate({
                    to: ENERGY_ROUTE,
                    params: { siteId },
                    search: next,
                    resetScroll: false,
                  })
                }
              />
              <Link
                to="/ghg-emission/$siteId/calorific-values"
                params={{ siteId }}
                search={{ month: String(month), year: String(year) }}
                className={buttonVariants({ variant: 'outline' })}
              >
                <SlidersHorizontal data-icon="inline-start" />
                {t('cvSettings')}
                {data?.customValues && <Badge variant="secondary">{cv('custom')}</Badge>}
              </Link>
            </>
          }
        />
        {query.isError ? (
          <SummaryError error={query.error} onRetry={() => void query.refetch()} />
        ) : !data ? (
          <div className="grid gap-6">
            <BlockSkeleton className="h-48" />
            <BlockSkeleton className="h-96" />
          </div>
        ) : (
          <div
            aria-busy={query.isPlaceholderData}
            className={cn(
              'grid animate-reveal gap-6 transition-opacity duration-200',
              query.isPlaceholderData && 'opacity-60',
            )}
          >
            {hasEnergy(data) ? (
              <Energy data={data} />
            ) : (
              <Card>
                <Empty className="p-10">
                  <EmptyDescription>{t('empty')}</EmptyDescription>
                </Empty>
              </Card>
            )}
          </div>
        )}
      </div>
    </SiteShell>
  )
}

function Energy({ data }: { data: EnergyAnalyticsOut }) {
  const theme = useChartTheme()
  // Two kinds of energy, two hues for the whole page; a kind's second part is a lighter step.
  const colors = useMemo(() => ({ nonRenewable: theme.lead, renewable: theme.steps[0] }), [theme])
  return (
    <>
      <div className="@container">
        <div className="grid gap-4 @4xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <TotalCard data={data} colors={colors} />
          <RenewableCard data={data} colors={colors} />
        </div>
      </div>
      <FlowCard data={data} colors={colors} />
      {data.fuels.length > 0 && <FuelTable data={data} />}
    </>
  )
}

interface Props {
  data: EnergyAnalyticsOut
  colors: { nonRenewable: string; renewable: string }
}

function TotalCard({ data, colors }: Props) {
  const t = useTranslations('summary.energy')
  const format = useDashboardFormat()
  const net = toNumber(data.totalNet)
  const gross = toNumber(data.totalGross)
  const kinds = [
    {
      key: 'nonRenewable',
      value: toNumber(data.nonRenewable),
      parts: [
        { key: 'fuelCombustion', value: data.fuelCombustion, color: colors.nonRenewable },
        {
          key: 'purchasedEnergy',
          value: data.purchasedEnergy,
          color: withAlpha(colors.nonRenewable, 0.45),
        },
      ],
    },
    {
      key: 'renewable',
      value: toNumber(data.renewable),
      parts: [
        { key: 'renewableElectricity', value: data.renewableElectricity, color: colors.renewable },
        {
          key: 'renewableFuels',
          value: data.renewableFuels,
          color: withAlpha(colors.renewable, 0.45),
        },
      ],
    },
  ] as const
  const parts = kinds.flatMap((kind) => [...kind.parts])
  return (
    <Card className="gap-5">
      <CardHeader>
        <CardTitle className="text-sm text-muted-foreground">
          <h2>{t('total')}</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-5">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
          <Figure value={format.pie(net)} unit={t('unit')} large />
          <p className="flex flex-wrap items-baseline gap-x-2 text-sm tabular-nums">
            <span className="text-muted-foreground">{t('gross')}</span>
            <span className="font-medium">
              {format.pie(gross)} {t('unit')}
            </span>
            {net > 0 && <span className="text-xs">{format.change(gross / net - 1)}</span>}
          </p>
        </div>
        <SplitBar
          values={parts.map((part) => toNumber(part.value))}
          fills={parts.map((part) => part.color)}
          titles={parts.map((part) => t(part.key))}
        />
        <div className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
          {kinds.map((kind) => (
            <section key={kind.key} className="grid content-start gap-3">
              <div className="grid gap-1">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <h3 className="font-medium">{t(kind.key)}</h3>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {t('ofTotal', { share: format.pieShare(kind.value, net) })}
                  </span>
                </div>
                <Figure value={format.pie(kind.value)} unit={t('unit')} />
              </div>
              <dl className="grid gap-2">
                {kind.parts.map((part) => (
                  <div key={part.key} className="flex items-baseline justify-between gap-3">
                    <dt className="flex min-w-0 items-baseline gap-2 text-muted-foreground">
                      <span
                        aria-hidden
                        className="size-2 shrink-0 rounded-full"
                        style={{ backgroundColor: part.color }}
                      />
                      {t(part.key)}
                    </dt>
                    <dd className="shrink-0 tabular-nums">
                      {format.pie(toNumber(part.value))}{' '}
                      <span className="text-xs text-muted-foreground">{t('unit')}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

function RenewableCard({ data, colors }: Props) {
  const t = useTranslations('summary.energy')
  const charts = useTranslations('dashboard.charts')
  const theme = useChartTheme()
  const format = useDashboardFormat()
  const net = toNumber(data.totalNet)
  const kinds = [
    { code: 'nonRenewable', value: toNumber(data.nonRenewable), color: colors.nonRenewable },
    { code: 'renewable', value: toNumber(data.renewable), color: colors.renewable },
  ] as const
  const share = format.pieShare(toNumber(data.renewable), net)
  const option = donutOption({
    slices: kinds.filter((kind) => kind.value > 0).map((kind) => ({ ...kind, name: t(kind.code) })),
    total: net,
    unit: t('renewable'),
    noData: charts('noData'),
    theme,
    format,
    centre: share,
  })
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>{t('renewableShare')}</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="grid flex-1 content-between gap-4">
        <EChart
          option={option}
          label={`${t('renewableShare')}: ${share}`}
          className="mx-auto h-48 max-w-56"
        />
        <dl className="grid gap-2">
          {kinds.map((kind) => (
            <div key={kind.code} className="flex items-baseline justify-between gap-3">
              <dt className="flex items-baseline gap-2 text-muted-foreground">
                <span
                  aria-hidden
                  className="size-2 shrink-0 rounded-full"
                  style={{ backgroundColor: kind.color }}
                />
                {t(kind.code)}
              </dt>
              <dd className="tabular-nums">
                {format.pie(kind.value)}{' '}
                <span className="text-xs text-muted-foreground">{t('unit')}</span>
              </dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  )
}

function useCategoryName() {
  const t = useTranslations('summary.energy')
  return (category: string) =>
    t.has(`categories.${category}`) ? t(`categories.${category}`) : category
}

function FlowCard({ data, colors }: Props) {
  const t = useTranslations('summary.energy')
  const charts = useTranslations('dashboard.charts')
  const theme = useChartTheme()
  const format = useDashboardFormat()
  const category = useCategoryName()
  const flow = energyFlow(
    data,
    {
      nonRenewable: t('nonRenewable'),
      renewable: t('renewable'),
      fuelCombustion: t('fuelCombustion'),
      purchasedEnergy: t('purchasedEnergy'),
      renewableElectricity: t('renewableElectricity'),
      renewableFuels: t('renewableFuels'),
      category,
    },
    colors,
  )
  const option = sankeyOption({ data: flow, noData: charts('noData'), theme, format })
  const title = t('flow')
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>{title}</h2>
        </CardTitle>
      </CardHeader>
      {/* Three steps with their names need more room than a phone has. */}
      <CardContent className="overflow-x-auto">
        <EChart option={option} label={t('flowLabel', { title })} className="h-80 min-w-xl" />
      </CardContent>
    </Card>
  )
}

function FuelTable({ data }: { data: EnergyAnalyticsOut }) {
  const t = useTranslations('summary.energy')
  const charts = useTranslations('dashboard.charts')
  const fuel = useTranslations('intensity.cv')('fuel')
  const format = useDashboardFormat()
  const category = useCategoryName()
  return (
    <Card className="gap-0 pb-0">
      <CardHeader className="border-b">
        <CardTitle>
          <h2>{t('fuels')}</h2>
        </CardTitle>
      </CardHeader>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-4">{fuel}</TableHead>
            <TableHead>{charts('category')}</TableHead>
            <TableHead className="text-right">{t('netEnergy')}</TableHead>
            <TableHead className="text-right">{t('grossEnergy')}</TableHead>
            <TableHead className="pr-4 text-right">{charts('emissions')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.fuels.map((row) => (
            <TableRow key={row.fuelKey}>
              <TableCell className="pl-4 font-medium">{row.fuelName}</TableCell>
              <TableCell className="text-muted-foreground">{category(row.category)}</TableCell>
              <TableCell className="text-right tabular-nums">
                {format.chart(toNumber(row.net))}
              </TableCell>
              <TableCell className="text-right tabular-nums">
                {format.chart(toNumber(row.gross))}
              </TableCell>
              <TableCell className="pr-4 text-right tabular-nums">
                {format.chart(toNumber(row.emission))}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Card>
  )
}
