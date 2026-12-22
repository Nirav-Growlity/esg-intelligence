import {
  Building,
  Building2,
  Factory,
  FlaskConical,
  Landmark,
  type LucideIcon,
  Store,
  Warehouse,
} from 'lucide-react'

import { isKnownType, type StoredType } from '@/lib/sites'

const TYPE_ICONS: Record<StoredType, LucideIcon> = {
  'Head Quarter': Landmark,
  Factory,
  Warehouse,
  'Corporate Office': Building2,
  'Sales Office': Store,
  'R&D / Analytical Lab': FlaskConical,
  'Branch Office': Building,
}

/** The icon of a facility type; a stored value outside the list gets the plain building. */
export function SiteIcon({ type, className }: { type: string; className?: string }) {
  const Icon = isKnownType(type) ? TYPE_ICONS[type] : Building2
  return <Icon aria-hidden className={className} />
}
