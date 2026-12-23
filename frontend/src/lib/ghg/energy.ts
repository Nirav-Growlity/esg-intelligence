/** A site's energy month as the Energy Flow chart draws it (ADR 0036). */
import type { EnergyAnalyticsOut } from '@/api/generated/model'
import type { FlowData } from '@/lib/dashboard/charts'
import { toNumber } from '@/lib/dashboard/format'

export interface EnergyNames {
  nonRenewable: string
  renewable: string
  fuelCombustion: string
  purchasedEnergy: string
  renewableElectricity: string
  renewableFuels: string
  category: (category: string) => string
}

export interface EnergyColors {
  nonRenewable: string
  renewable: string
}

export const hasEnergy = (data: EnergyAnalyticsOut) =>
  toNumber(data.totalNet) > 0 || data.fuels.length > 0

/** Each kind of energy above 0 flowing into its parts, and the burned fuels into their
 * categories. Everything keeps the colour of its kind. */
export function energyFlow(
  data: EnergyAnalyticsOut,
  names: EnergyNames,
  colors: EnergyColors,
): FlowData {
  const nodes: FlowData['nodes'] = []
  const links: FlowData['links'] = []

  const kind = (key: 'nonRenewable' | 'renewable', parts: { key: PartKey; fuels: boolean }[]) => {
    const total = toNumber(data[key])
    if (!(total > 0)) return
    const color = colors[key]
    nodes.push({ id: key, name: names[key], color, total })
    const flow = (source: string, sourceName: string, id: string, name: string, value: number) =>
      links.push({ source, target: id, value, sourceName, targetName: name })
    for (const part of parts) {
      const value = toNumber(data[part.key])
      if (!(value > 0)) continue
      nodes.push({ id: part.key, name: names[part.key], color, total: value })
      flow(key, names[key], part.key, names[part.key], value)
      if (!part.fuels) continue
      for (const [category, net] of byCategory(data, key === 'renewable')) {
        const id = `${part.key}:${category}`
        nodes.push({ id, name: names.category(category), color })
        flow(part.key, names[part.key], id, names.category(category), net)
      }
    }
  }

  kind('nonRenewable', [
    { key: 'fuelCombustion', fuels: true },
    { key: 'purchasedEnergy', fuels: false },
  ])
  kind('renewable', [
    { key: 'renewableElectricity', fuels: false },
    { key: 'renewableFuels', fuels: true },
  ])
  return { nodes, links }
}

type PartKey = 'fuelCombustion' | 'purchasedEnergy' | 'renewableElectricity' | 'renewableFuels'

/** Net energy per fuel category, largest first. */
function byCategory(data: EnergyAnalyticsOut, renewable: boolean): [string, number][] {
  const sums = new Map<string, number>()
  for (const fuel of data.fuels) {
    if (fuel.renewable !== renewable) continue
    sums.set(fuel.category, (sums.get(fuel.category) ?? 0) + toNumber(fuel.net))
  }
  return [...sums].filter(([, net]) => net > 0).sort((a, b) => b[1] - a[1])
}
