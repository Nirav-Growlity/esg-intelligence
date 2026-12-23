/** The sizes an organization picks from, as they are saved (config.tsx, organization_employee). */
export const EMPLOYEES = [
  '1_50_employee',
  '51_100_employee',
  '101_500_employee',
  '500+_employee',
] as const

/** "101_500_employee" reads "101–500"; any other stored value shows as it is. */
export function employeeLabel(value: string): string {
  const size = /^([\d_+]+)_employee$/.exec(value)?.[1]
  return size ? size.replace('_', '–') : value
}
