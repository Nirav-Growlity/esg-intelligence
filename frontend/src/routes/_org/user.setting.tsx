import { createFileRoute } from '@tanstack/react-router'

import { ProfileSettings } from '@/components/profile-settings'

export const Route = createFileRoute('/_org/user/setting')({ component: ProfileSettings })
