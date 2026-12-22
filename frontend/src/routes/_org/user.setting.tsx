import { createFileRoute, redirect } from '@tanstack/react-router'

/** Today's profile address (accounts.md); the profile is a section of Settings (ADR 0035). */
export const Route = createFileRoute('/_org/user/setting')({
  beforeLoad: () => {
    throw redirect({ to: '/setting/$tab', params: { tab: 'profile' }, replace: true })
  },
})
