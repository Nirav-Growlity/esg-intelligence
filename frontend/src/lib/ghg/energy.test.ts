import type { EnergyAnalyticsOut } from '@/api/generated/model'

import { energyFlow, hasEnergy } from './energy'

const NAMES = {
  nonRenewable: 'Non-Renewable Energy',
  renewable: 'Renewable Energy',
  fuelCombustion: 'Fuel Combustion',
  purchasedEnergy: 'Purchased Energy',
  renewableElectricity: 'Renewable Electricity',
  renewableFuels: 'Renewable Fuel Combustion',
  category: (category: string) => category,
}
const COLORS = { nonRenewable: '#111111', renewable: '#222222' }

const fuel = (fuelKey: string, category: string, net: string, renewable = false) => ({
  fuelKey,
  fuelName: fuelKey,
  category,
  renewable,
  net,
  gross: net,
  emission: '0',
})

const energy = (over: Partial<EnergyAnalyticsOut>): EnergyAnalyticsOut => ({
  siteName: 'Site',
  month: 12,
  year: 2026,
  totalNet: '0',
  totalGross: '0',
  nonRenewable: '0',
  fuelCombustion: '0',
  purchasedEnergy: '0',
  renewable: '0',
  renewableElectricity: '0',
  renewableFuels: '0',
  customValues: false,
  fuels: [],
  ...over,
})

describe('energyFlow', () => {
  it('runs from the kind of energy through its part to the fuel categories', () => {
    const { nodes, links } = energyFlow(
      energy({
        totalNet: '157.03',
        nonRenewable: '147.03',
        fuelCombustion: '145.83',
        purchasedEnergy: '1.2',
        renewable: '10',
        renewableFuels: '10',
        fuels: [
          fuel('natural_gas', 'Gaseous fuels', '100.83'),
          fuel('lpg', 'Gaseous fuels', '40'),
          fuel('diesel', 'Liquid fuels', '5'),
          fuel('wood', 'Biomass', '10', true),
        ],
      }),
      NAMES,
      COLORS,
    )
    expect(links.map((l) => [l.sourceName, l.targetName, Number(l.value.toFixed(2))])).toEqual([
      ['Non-Renewable Energy', 'Fuel Combustion', 145.83],
      ['Fuel Combustion', 'Gaseous fuels', 140.83],
      ['Fuel Combustion', 'Liquid fuels', 5],
      ['Non-Renewable Energy', 'Purchased Energy', 1.2],
      ['Renewable Energy', 'Renewable Fuel Combustion', 10],
      ['Renewable Fuel Combustion', 'Biomass', 10],
    ])
    expect(new Set(nodes.map((n) => n.id)).size).toBe(nodes.length)
    expect(nodes.find((n) => n.name === 'Biomass')?.color).toBe(COLORS.renewable)
    expect(nodes.find((n) => n.name === 'Liquid fuels')?.color).toBe(COLORS.nonRenewable)
  })

  it('leaves out whatever is 0', () => {
    const { nodes, links } = energyFlow(
      energy({ totalNet: '4', renewable: '4', renewableElectricity: '4' }),
      NAMES,
      COLORS,
    )
    expect(nodes.map((n) => n.name)).toEqual(['Renewable Energy', 'Renewable Electricity'])
    expect(links).toHaveLength(1)
  })
})

describe('hasEnergy', () => {
  it('is false only for a month with no energy and no fuel', () => {
    expect(hasEnergy(energy({}))).toBe(false)
    expect(hasEnergy(energy({ totalNet: '1.2' }))).toBe(true)
    expect(hasEnergy(energy({ fuels: [fuel('hydrogen', 'Unknown', '0')] }))).toBe(true)
  })
})
