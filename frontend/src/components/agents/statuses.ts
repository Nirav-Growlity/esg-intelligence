export const STATUSES = ['pending', 'confirmed', 'rejected', 'failed', 'expired'] as const
export type Status = (typeof STATUSES)[number]
