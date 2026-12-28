import type { ResultPart } from '@/api/generated/model'

import { EmissionsCard } from './emissions-card'
import { EntriesCard } from './entries-card'
import { GapsCard } from './gaps-card'

/** What a lookup found, drawn from the server's own result. */
export function ResultCard({ part }: { part: ResultPart }) {
  const { result } = part
  switch (result.kind) {
    case 'entries':
      return <EntriesCard result={result} />
    case 'gaps':
      return <GapsCard result={result} />
    default:
      return 'groupBy' in result ? <EmissionsCard result={result} view={part.view} /> : null
  }
}
