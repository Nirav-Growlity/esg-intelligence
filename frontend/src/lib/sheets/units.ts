/** The units a sheet names, to catch one read as another: 12 under "Qty (MWh)" is not 12 kWh. The
 * server knows the same ones (`backend/documents/units.py`). One that is not listed is nobody's
 * mistake. */
const SPELLINGS: Record<string, Record<string, string>> = {
  energy: {
    Wh: 'wh watthour',
    kWh: 'kwh kwhr kilowatthour',
    MWh: 'mwh mwhr megawatthour',
    GWh: 'gwh gwhr gigawatthour mu',
    MJ: 'mj megajoule',
    GJ: 'gj gigajoule',
    TJ: 'tj terajoule',
    therm: 'therm',
    MMBtu: 'mmbtu',
  },
  weight: {
    g: 'g gm gram',
    lb: 'lb pound',
    kg: 'kg kilo kilogram',
    quintal: 'quintal qtl',
    t: 't mt ton tonne',
  },
  volume: {
    l: 'l lt ltr litre liter',
    gal: 'gal gallon',
    m3: 'kl kilolitre kiloliter m3 cbm cum',
  },
  distance: { km: 'km kilometre kilometer', mi: 'mi mile' },
}

const KINDS = new Map(
  Object.entries(SPELLINGS).flatMap(([kind, units]) =>
    Object.keys(units).map((unit) => [unit, kind] as const),
  ),
)
const UNITS = new Map(
  Object.values(SPELLINGS)
    .flatMap((units) => Object.entries(units))
    .flatMap(([unit, names]) => names.split(' ').map((name) => [name, unit] as const)),
)

/** Any of them, for a longer pattern. */
export const UNIT_NAME = `(?:${[...UNITS.keys(), 'm³'].sort((a, b) => b.length - a.length).join('|')})s?`

const joined = (text: string) =>
  text
    .replace(/³/g, '3')
    .replace(/cubic\s+met(?:re|er)s?/gi, 'm3')
    .replace(/metric\s+(?=ton)/gi, '')

/** The different units in a text, each as the text writes it. */
function unitsNamed(text: string): Map<string, string> {
  const found = new Map<string, string>()
  for (const [word] of joined(text).matchAll(/(?<![\p{L}'’])\p{L}[\p{L}\d]*/gu)) {
    const name = word.toLowerCase()
    const unit = UNITS.get(name) ?? UNITS.get(name.replace(/s$/, ''))
    if (unit) found.set(unit, word)
  }
  return found
}

/** The unit that the first of the texts to name any names; none when that one names several. */
export function unitNamed(texts: readonly string[]): string | undefined {
  for (const text of texts) {
    const units = [...unitsNamed(text).values()]
    if (units.length) return units.length === 1 ? units[0] : undefined
  }
  return undefined
}

/** Whether a text names the unit, however either writes it. */
export function saysUnit(text: string, unit: string): boolean {
  const known = [...unitsNamed(unit).keys()].at(0)
  return known !== undefined && unitsNamed(text).has(known)
}

/** Whether a text names a unit of the same thing: kg and tonnes, not kg and km. */
export function sameMeasure(text: string, unit: string): boolean {
  const kindsIn = (of: string) => [...unitsNamed(of).keys()].map((known) => KINDS.get(known))
  return kindsIn(text).some((kind) => kindsIn(unit).includes(kind))
}

export const isUnitField = (id: string) => /(?:^|_)unit$/.test(id)
