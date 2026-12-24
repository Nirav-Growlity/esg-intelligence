# approvals

Maker-checker for GHG entries, staff change requests and edit-access requests (M6, `docs/spec/approvals.md`, `docs/spec/permissions.md` "Edit-access requests").

## Owns

- `models.py`: `ChangeRequest` and `AccessRequest`, both tenancy `platform` (`PlatformManager`). Statuses: change `pending`, `applying` (migrated rows only), `approved`, `rejected`, `cancelled`; access `pending`, `approved`, `rejected`, `revoked`, `cancelled`. "Expired" is never stored.
- Migrations: `0001_initial`; `0002_row_security` (`tenancy.rls.platform_policies`: platform scope only; the auth scope reads its own access requests for the grant check).
- `holds.py`: `CHANGE_TYPES` (today's keys, each fixed to one operation), `hold(ctx, change_type, data, target_id=, org_id=)`, the value loaders and the comparison rules ported from `ChangeRequests.ts` (`comparable`, `diff`, `changed_since`, `full_form`), `waiting_target_ids`.
- `operations/changes.py`: `approvals.decide_change` (approve or reject one request).
- `operations/access.py`: `approvals.request_access` (201), `approvals.cancel_access`, `approvals.decide_access` (approve, reject, revoke).
- `requests_api.py`: `GET /approvals/changes?view=pending|history&orgId=`, `GET /approvals/changes/{id}`, `GET /approvals/changes/waiting?targetType=organizations|sites|users`, `GET /approvals/access?view=mine|pending|active|history&orgId=`, `GET /approvals/pending_counts`. `orgId` narrows a list after the view's own permission check; it never widens it.

## Invariants

- A change by Admin or Admin User to an organization (update, delete), a site (create, update, delete, lock, unlock) or a user (create, update, delete) is held: the operation calls `hold` where today's route calls `holdForApproval`, so the checks before it still refuse and the rest run on approve. Super Admin, org users and login as apply directly. An organization create is never held. Resending an invite is never held (ADR 0019).
- `hold` raises `operations.core.Held`; the runner keeps its writes and HTTP answers 202 `{pending, changeRequestId, detail}`. A dry run answers 202 with `changeRequestId` null and saves nothing.
- Only differing fields are stored (feature access per key); nothing differing is 400 "Nothing was changed." (not for delete, lock, unlock). One open request per record, enforced by the partial unique index `change_request_one_open`; creates have no record.
- Decisions are Super Admin only, checked in the operation. Approve runs the type's operation as the Super Admin through `run_operation`, so its own permission check, savepoint and audit apply. A failed approve rolls back the change, puts the request back to pending with `last_error`, and answers 409 with the writes kept (`OperationError(keep_writes=True)`). One transaction: nothing is ever left `applying`.
- An approve first checks that the fields the request changes still hold their old values ("This record changed after the request…"), except for deletes, which replay as sent.
- A grant lets the staff member write while logged in as that org until `expires_at` (database clock). `accounts.principal.resolve` checks it on every request; `operations.core` refuses a write without one with 403 `impersonation_read_only`. The session is never ended for it.
- Change and access audit rows are module `admin` with no org, so they stay off the organization's log.
- A held organization update with a logo keeps the original file under `organizations/<code>/pending/` and its key, name and type in `ChangeRequest.file` (today's `file_json`); a held removal stores `remove_company_image` in the payload. Approve replays the file through `orgs.update` (a missing file puts the request back to pending, 409); approve and reject delete it after commit. `GET /approvals/changes/{id}/logo` shows it to Super Admin. The held file is put after commit; a failed put cancels the request. An approved logo whose put fails after commit goes back to pending with `APPLY_FAILED` and keeps its file (`orgs.logo.put_failure_handler`).
- A held change and an edit-access request tell every active Super Admin in the same transaction (`notifications.producers`), so a failed insert rolls the request back, as today.

## Tests

`tests/test_change_requests.py`, `tests/test_access_requests.py`, `tests/test_tenant_isolation.py` (platform rows), the held rows of `tests/test_orgs_permissions.py`, `tests/test_sites_permissions.py` and `tests/test_accounts_matrix.py`. Helpers in `tests/approvals_requests_factories.py`.

## GHG approvals

- `approvals.decide_ghg` (`operations/ghg.py`): the org admin approves or rejects 1 to 50 entries (Q and C rows; both live in `ghg_entry`, ADR 0019), with today's checks in today's order and today's messages. One transaction, all-or-nothing. One audit row per entry, module `approvals`, object type `entries` or `ghg_protocol_entries` by code family.
- Reads (`ghg_api.py`): `GET /approvals/ghg` (the queue for one year) and `GET /approvals/ghg/pending-review` (rows in review per site and month, plus the Sites badge total). Org admin only.
- The switch (`maker_checker.py`): `set_maker_checker(org, enabled, actor_user_id)` runs inside the org update or create operation, in the org's scope. Off is refused (409) while a row outside a locked site is in review. Off soft-deletes rejected rows and the Q17s of rejected Q4s. On approves every row and clears the approver fields. Locked sites are left alone; `ghg.operations.catch_up_unlocked_site` brings them up to date when they are unlocked.
- Invariant: what counts toward totals is `ghg.totals.rows.counted_entries`. Don't filter by approval status anywhere else.
