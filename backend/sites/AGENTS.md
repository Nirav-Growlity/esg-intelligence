# sites

An organization's sites, who is assigned to them, the plan's site limit and the lock that brings an org back under it (sites.md, permissions.md "Org users").

## Owns

- `models.py`: `Site` (tenancy `org`; status live, locked or deleted; `OrgScopedManager`), `SiteAssignment` (tenancy `org`; one row per user and site, table `sites_assignment`).
- `limits.py`: the plan limits (premium 20, pro 10, basic 5), `site_limit` (the org's own limit wins; 0 means no limit), `live_count`, `over_limit`.
- `access.py`: who reaches which site (`reaches_all_sites`, `assigned_site_ids`, `reachable_sites`) and `site_gate`, the screen a signed-in user lands on first (`ok`, `no_assign`, `site_locked`, `lock_sites`, checked in today's order).
- `fields.py`: the site form checks, with today's messages and their order.
- `operations.py`: `sites.create`, `sites.update`, `sites.delete`, `sites.lock`, `sites.unlock`, `sites.set_facility_area`.
- `api.py`: `GET /api/v1/sites/list?month&year` (each site's GHG `completion` and `emission` per scope key `1`, `2`, `3`, `3-ghg` from `ghg.site_summary`, and `entryPage` for someone other than the org admin with exactly one site), `GET /sites/org/{org_id}` (staff), `GET /sites/{id}/facility_area`, `GET /sites/access` (gate, pending lock, the org admin to contact).
- Migration `0002_row_security`: the RLS policies and the same-org foreign keys `(org_id, site_id)` and `(org_id, user_id)` on `sites_assignment`.

## Invariants

- Org side: the org admin creates, edits, deletes and locks; an owner or manager may while the org has no org admin (the FIX in `_platform/auth-and-permissions.md` on shared user and site routes; the same rule as editing the org profile). Staff need their `organizations.*` grant, name the org, and act in it through `scoped(current().acting_in(org_id))`.
- Staff other than Super Admin get 403 on every site write until change requests arrive (M6); today those are held for approval. Unlock is staff only.
- The limit is checked with the org row locked `FOR NO KEY UPDATE` (so foreign-key inserts aren't blocked), so two saves can't both pass it. Create answers "Please upgrade to add more." at the limit, before any approval hold. Unlock refuses at the limit.
- An org admin over the limit must lock exactly `live - limit` sites at once; staff lock one at a time. Locked sites stay listed for the org admin and staff and drop out of everyone's reach.
- Delete is a soft delete and never checks status. It soft-deletes the site's undeleted GHG entries in the same transaction; the audit row's `before._meta` counts them (`ghg_entries_deleted`). Deleting an org marks its sites deleted.
- Unlock with maker-checker off catches the site up: rejected entries (and the Q17s of rejected Q4s) are deleted with audit rows, the rest approved (setting.ts:51).
- An assignment can only join a user and a site of the same org; the database refuses anything else.
- Every write audits with module `organization`, object type `sites` and the site's id, summary `"<Added|Updated|Locked|Unlocked> site <name>"` or `"Deleted site <name> and its data"`.
- Not yet built: approval holds and the "Waiting for approval" chip (M6). ESG submissions and snapshots on delete and unlock arrive with their modules.

## Tests

`tests/test_sites_operations.py`, `tests/test_sites_access.py`, `tests/test_sites_permissions.py` (the sites rows of the permission matrix), `tests/test_org_users.py` (site assignments), `tests/test_tenant_isolation.py`.
