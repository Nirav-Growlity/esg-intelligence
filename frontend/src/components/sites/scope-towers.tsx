interface Tower {
  key: string
  label: string
  color: string
  answered: number
  total: number
}

const HALF_WIDTH = 13
const HALF_DEPTH = 6.5
const HEIGHT = 64
const STEP = 31

/** The outlines of a run of floors, one path per face. */
function faces(centre: number, total: number, from: number, to: number) {
  const floor = HEIGHT / total
  const gap = Math.min(1.5, floor * 0.3)
  const left = centre - HALF_WIDTH
  const right = centre + HALF_WIDTH
  let top = ''
  let front = ''
  let side = ''
  for (let n = from; n < to; n++) {
    const low = HEIGHT + HALF_DEPTH - n * floor
    const high = low - floor + gap
    top += `M${left} ${high}L${centre} ${high - HALF_DEPTH}L${right} ${high}L${centre} ${high + HALF_DEPTH}z`
    front += `M${left} ${low}L${centre} ${low + HALF_DEPTH}V${high + HALF_DEPTH}L${left} ${high}z`
    side += `M${right} ${low}L${centre} ${low + HALF_DEPTH}V${high + HALF_DEPTH}L${right} ${high}z`
  }
  return { top, front, side }
}

const mix = (color: string, share: number, base: string) =>
  `color-mix(in srgb, ${color} ${share}%, ${base})`

/** A tower per scope with a floor per question, coloured as far up as they are answered
 * (ADR 0032). Hidden from screen readers: the figures beside it say the same. */
export function ScopeTowers({ towers }: { towers: Tower[] }) {
  const width = (towers.length - 1) * STEP + HALF_WIDTH * 2
  const height = HEIGHT + HALF_DEPTH * 2
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width={width}
      height={height}
      className="shrink-0"
      aria-hidden
    >
      {towers.map(({ key, label, color, answered, total }, index) => {
        // A scope with no questions still stands as one empty block.
        const floors = Math.max(total, 1)
        const built = Math.min(answered, total)
        const centre = HALF_WIDTH + index * STEP
        const done = faces(centre, floors, 0, built)
        const open = faces(centre, floors, built, floors)
        return (
          <g key={key}>
            <title>{`${label}: ${answered}/${total}`}</title>
            {/* Tops first: each floor's top is covered by the sides of the floor above. */}
            <path d={done.top} fill={mix(color, 75, 'white')} />
            <path d={done.front} fill={color} />
            <path d={done.side} fill={mix(color, 70, 'black')} />
            <path d={open.top} fill={mix('var(--foreground)', 16, 'var(--card)')} />
            <path d={open.front} fill={mix('var(--foreground)', 11, 'var(--card)')} />
            <path d={open.side} fill={mix('var(--foreground)', 7, 'var(--card)')} />
          </g>
        )
      })}
    </svg>
  )
}
