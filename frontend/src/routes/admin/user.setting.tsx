import { createFileRoute } from '@tanstack/react-router'

import { ProfileSettings } from '@/components/profile-settings'

export const Route = createFileRoute('/admin/user/setting')({ component: ProfileSettings })
