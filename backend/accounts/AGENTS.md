# accounts

People who sign in, how they sign in, and what they may do (accounts.md, permissions.md, ADR 0010).

## Owns

- `models.py`: `User` (one org per user, client `role`, optional `platform_role`, stored `staff_permissions`, `status` invited or active), `PlatformRoleSetting`, `OneTimeLink` (hashed invite and reset links).
- Sign-in on django-allauth headless: `adapter.py` (expiry check, inactive and invited accounts, codes for active accounts only, reset cooldown, sign-in log), `backends.py`, `auth_urls.py` (the endpoints mounted at `/api/auth/`, each in the auth scope), `signals.py` (sign-in audit), `sessions.py` ("keep me signed in", the 1-day cap, login-as lifetime), `links.py`, `invitations.py`, `mail.py`, `passwords.py`.
- `hashers.py`: today's password hashes carried over by the import (ADR 0026): `legacy_bcrypt` (checked, never made) and `legacy_sha256` (today's SHA-256 hex inside PBKDF2). New hashes are Argon2id; Django re-hashes an old one at the next sign-in.
- Who is calling: `principal.py` (`resolve` with the live checks, `live_check` for one user, also run on every agent token, `Principal` with `agent_client_id` and `agent_scopes` for a token, `StaffContext`, `scope_for`), `http_auth.py` (Ninja `SessionAuth` and `PublicAuth`), `staff.py` (the 26 staff grants and defaults; `emission_factors.manage` and `.approve` from ADR 0013).
- Operations (`operations/`): `accounts.change_name`, `accounts.change_password`, `accounts.accept_invitation`, `accounts.resend_invite`, `accounts.start_login_as`, `accounts.stop_login_as`, `users.create`, `users.update`, `users.delete`, `org_users.create`, `org_users.update`, `org_users.delete` (an org admin's own users and their sites, `operations/org_users.py`), `roles.create_user`, `roles.add_staff`, `roles.rename`, `roles.remove`, `roles.set_permissions`.
- Reads (`api.py`, under `/api/v1/accounts/`): `session` (its org carries `agentsEnabled`, ADR 0025), `login_as_target`, `users`, `org_users`, `platform_users`, `staff_search`, `check_invitation`.
- `POST /api/v1/accounts/locale` (`accounts_set_locale`, today's `POST /api/user/locale`): any visitor (`PublicAuth`, CSRF-checked), sets `NEXT_LOCALE` and `app_locale` for a year, not httpOnly. It saves nothing, so it is not an operation and writes no audit row.

## Invariants

- Every API request re-runs the live checks: a deleted or inactive user, a deleted org or an expired subscription ends the session (401 `session_ended` with a `reason`). Login as is exempt from the inactive, deleted-org and expiry checks, never from a deleted user or a missing org, and ends when the staff member loses `organizations.context_switch`.
- Users are found by email only in the auth scope (`tenancy`); everywhere else the identity filter limits users to yourself and your org, or everyone after a staff check in platform scope.
- Every mail is today's card (`templates/mail/card.html`) beside the plain text, its words from `messages/en/mail.json`: today's mails are English whatever the reader's locale. An operation sends its mail as the last step of `execute` with `mail.send_now`, so a failed send turns into `mailSent: false` (the change stays saved, as today) instead of a 500; a dry run sends nothing and answers `mailSent: null`. The send happens inside the transaction, so the SMTP connection times out after 10 s (`MAILERS`) rather than hold row locks; the rare rollback after a send leaves a link that no longer works. An approved "Add user" passes its `mailSent` on in the decision. Sign-in mails from allauth (reset, code) send after commit and only log a failure, so the reply never tells who has an account. Mail bodies are never logged (S21).
- No password is ever mailed. New accounts are invited; a link is single use (setting a password deletes all the user's links), and only its SHA-256 is stored.
- Setting or resetting a password ends the user's other sessions (Django's session auth hash); `change_password` keeps the current one through `after_save`.
- Super Admin's grants are computed, never stored. A platform role switched off in `PlatformRoleSetting` gives its holders no staff context.
- Login as is read-only except for Super Admin. Staff other than Super Admin have user changes held for Super Admin approval (202, `approvals.holds`); resending an invite applies directly for `users.update` holders (ADR 0019).
- An org admin manages only Owners and Managers of their own org, each with at least one live or locked site of that org; another org admin is never edited or removed there. The user limit is checked with the org row locked `FOR UPDATE`.
- Sign-in events are audited with `audit.writer.record_auth_event`, which never blocks signing in or out.

## Tests

`tests/test_sign_in.py` (ADR 0010 flows through allauth), `tests/test_accounts_self.py`, `tests/test_locale.py`, `tests/test_accounts_invitation.py`, `tests/test_login_as.py`, `tests/test_users_staff.py`, `tests/test_role_management.py`, `tests/test_org_users.py`, `tests/test_accounts_matrix.py` (the accounts and permissions rows of the permission matrix).
