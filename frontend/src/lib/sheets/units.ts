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

const SHORT = /(?<![\p{L}\d])\p{L}{1,2}(?![\p{L}\d])/gu

/** A title without the letters that only look like a unit: "M G Road" is not in grams. One of a
 * letter or two counts in brackets or after "in"; kg and km are nothing else. */
export const withoutLetters = (title: string) =>
  title.replace(SHORT, (word, at: number) => {
    const isUnit =
      /^k[gm]$/i.test(word) ||
      (/(?:[([]|\bin)\s*$/i.test(title.slice(0, at)) &&
        /^\s*(?:$|[)\].,;:])/.test(title.slice(at + word.length)))
    return isUnit ? word : ' '
  })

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

const RESULT = new RegExp(String.raw`(?<!\p{L})${UNIT_NAME}[\s.]*(?:of\s+)?co\s?[2₂]`, 'iu')

/** Whether what stands as a unit is that of an emission result: t CO2e are no tonnes of fuel. */
export const isResult = (text: string) => RESULT.test(text)

/** A weight, which has the list of the freight's unit beside it. */
export const WEIGHT = /no_of_tonne$/

export const isUnitField = (id: string) => /(?:^|_)unit$/.test(id)

/** The metric units that are powers of ten of each other, by the zeros between them. */
const ZEROS: Partial<Record<string, readonly [of: string, zeros: number]>> = {
  g: ['g', 0],
  kg: ['g', 3],
  quintal: ['g', 5],
  t: ['g', 6],
  l: ['l', 0],
  m3: ['l', 3],
  Wh: ['Wh', 0],
  kWh: ['Wh', 3],
  MWh: ['Wh', 6],
  GWh: ['Wh', 9],
  MJ: ['MJ', 0],
  GJ: ['MJ', 3],
  TJ: ['MJ', 6],
  km: ['km', 0],
  mi: ['mi', 0],
}
// Million litres are no litres.
const COUNTED = /\d{3}|\b(?:hundred|thousand|lakh|lac|crore|million|billion|cr|mn|mln|bn)s?\b/i

/** How many places the decimal point moves when an amount goes from one unit to the other; `null`
 * when that is no exact step between metric units (ADR 0041, decision 6). */
export function shift(from: string, to: string): number | null {
  const [a, b] = [from, to].map((text) => {
    const units = COUNTED.test(text) ? [] : [...unitsNamed(text).keys()]
    return units.length === 1 ? ZEROS[units[0]] : undefined
  })
  return a && b && a[0] === b[0] ? a[1] - b[1] : null
}

/** A multiplication would leave 0.5823000000000001 of 582.3 kg. */
export function movePoint(value: number, by: number): number {
  const [digits, power = '0'] = String(value).split('e')
  return Number(`${digits}e${Number(power) + by}`)
}
