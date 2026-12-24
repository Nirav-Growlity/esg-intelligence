/** Reading an organization's feature access: the catalog's areas and what is on in each. */
import type { CatalogNode } from '@/api/generated/model'
import { effectiveState, type FeatureStates } from '@/lib/access'

export const flatten = (nodes: readonly CatalogNode[]): CatalogNode[] =>
  nodes.flatMap((node) => [node, ...flatten(node.children)])

/** How many features under an area work, counting a locked or hidden parent. */
export function enabledIn(area: CatalogNode, states: FeatureStates) {
  const under = flatten(area.children)
  return {
    on: under.filter(({ key }) => effectiveState(states, key) === 'enabled').length,
    total: under.length,
  }
}

export interface FeatureLine {
  node: CatalogNode
  depth: number
}

export function linesOf(nodes: readonly CatalogNode[], depth = 0): FeatureLine[] {
  return nodes.flatMap((node) => [{ node, depth }, ...linesOf(node.children, depth + 1)])
}

/** The features whose name holds the text, with the way down to each and all that is under it. */
export function matchingFeatures(
  nodes: readonly CatalogNode[],
  query: string,
  depth = 0,
): FeatureLine[] {
  const text = query.trim().toLowerCase()
  return nodes.flatMap((node) => {
    if (node.label.toLowerCase().includes(text)) return linesOf([node], depth)
    const under = matchingFeatures(node.children, query, depth + 1)
    return under.length ? [{ node, depth }, ...under] : []
  })
}

/** The areas an organization doesn't have all of. */
export function limitedAreas(catalog: readonly CatalogNode[], states: FeatureStates) {
  return catalog
    .map((area) => ({
      key: area.key,
      label: area.label,
      state: effectiveState(states, area.key),
      ...enabledIn(area, states),
    }))
    .filter(({ state, on, total }) => state !== 'enabled' || on < total)
}
