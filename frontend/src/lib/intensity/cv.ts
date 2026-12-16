/** The calorific value settings screen's edits and the batch it saves (CVSettingsModal.tsx). */
import type { FuelCvChange, FuelCvSettingOut } from '@/api/generated/model'

/** What the person typed in a row; a field left alone is undefined. */
export interface Draft {
  net?: string
  gross?: string
  reset?: boolean
}

export type Drafts = Record<string, Draft>

export const rowKey = (row: Pick<FuelCvSettingOut, 'fuelTypeKey' | 'unit'>) =>
  `${row.fuelTypeKey}:${row.unit}`

const isNumber = (text: string) => text.trim() !== '' && Number.isFinite(Number(text))

/** The values a row's inputs show: the typed text, else the site's value, else the table's. A
 * row being reset shows the table's values. */
export function shown(row: FuelCvSettingOut, draft: Draft | undefined) {
  if (draft?.reset) return { net: row.systemNetCv, gross: row.systemGrossCv ?? '' }
  return {
    net: draft?.net ?? row.customNetCv ?? row.systemNetCv,
    gross: draft?.gross ?? row.customGrossCv ?? row.systemGrossCv ?? '',
  }
}

export type RowStatus = 'default' | 'custom' | 'resetting'

export function status(row: FuelCvSettingOut, draft: Draft | undefined): RowStatus {
  if (draft?.reset) return 'resetting'
  return row.isCustom || change(row, draft) ? 'custom' : 'default'
}

/** The change a row sends, as today's modal builds it:
 * - a reset of a site value deletes it; a reset of a default row sends nothing;
 * - a net value saves with the gross value being edited, else the site's stored gross value
 *   (not the table's, so a default row saved with only a net value has no gross value);
 * - a gross value alone saves with the net value in force (the site's, else the table's);
 * - a cleared or unreadable net value sends nothing unless the gross value was edited too. */
export function change(row: FuelCvSettingOut, draft: Draft | undefined): FuelCvChange | null {
  if (!draft) return null
  const key = { fuelTypeKey: row.fuelTypeKey, unit: row.unit }
  if (draft.reset) return row.isCustom ? { ...key, action: 'delete' } : null
  const { net: netText, gross: grossText } = draft
  if (netText === undefined && grossText === undefined) return null
  let net: string
  if (netText === undefined) net = row.customNetCv ?? row.systemNetCv
  else if (isNumber(netText)) net = netText.trim()
  else if (grossText === undefined) return null
  else net = row.systemNetCv
  let gross: string | null = row.customGrossCv
  if (grossText !== undefined) gross = isNumber(grossText) ? grossText.trim() : null
  return { ...key, netCvValue: net, grossCvValue: gross, action: 'save' }
}

export function changes(rows: FuelCvSettingOut[], drafts: Drafts): FuelCvChange[] {
  return rows.flatMap((row) => {
    const next = change(row, drafts[rowKey(row)])
    return next ? [next] : []
  })
}
