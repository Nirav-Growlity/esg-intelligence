# notifications

The two in-app inboxes (M9, `docs/spec/notifications.md`, `docs/spec/_platform/notifications.md`; ADR 0024 point 4). Email is `accounts.mail`.

## Owns

- `models.py`: `Notification` (`notifications` table). A user-inbox row has its recipient's org; a Super Admin's row has no org and names the organization it concerns in `about_org`.
- Migrations: `0001_initial`; `0002_row_security`: a row is reachable in its own org's scope, a row with no org only in platform scope, and platform scope reads every row. Neither an org scope nor no scope reaches a Super Admin's row.
- `producers.py`: `notify` (one row per recipient; `ignore_duplicates` for today's duplicate-safe insert), `super_admins`, and the three first-release producers: `change_requested` (`approvals.holds.hold`), `access_requested` (`approvals.request_access`), `organization_created` (`orgs.create` by Admin or Admin User).
- `inbox.py`: the page, cursor and limit rules and the caller checks both inboxes share.
- `api.py`: `GET /notifications/inbox` (own rows in own org; no org is 401) and `GET /notifications/admin` (Super Admin; adds `organizationName` and `pendingApprovals`).
- `operations.py`: `notifications.mark_read` (keeps the first read time), `notifications.clear`, `notifications.admin_mark_read` (sets the time again, as today), `notifications.admin_clear`.

## Invariants

- No endpoint creates a notification. A producer inserts inside its own operation, so a failed insert rolls the save back, and a dry run inserts nothing (today, B15 kept).
- Stored titles and messages are today's English text, so imported rows (M11) read the same; the screens translate the fixed titles by type.
- Organization updates and deletes by Admin or Admin User are always held, and approve saves as the Super Admin, so only a create sends `admin.organization.changed`.
- Inbox writes are audited: module `notifications` for the user inbox (hidden from the org's log, `audit.visibility.HIDDEN_FROM_ORG`), module `admin` for the Super Admin's, as today's clear.
- No first-release event writes to a user inbox; the screens and routes exist as today.

## Tests

`tests/test_notifications.py`; the isolation rows in `tests/test_tenant_isolation.py`.
