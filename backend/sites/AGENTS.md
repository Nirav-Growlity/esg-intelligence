# sites

An organization's sites, who is assigned to them, the plan's site limit and the lock that brings an org back under it (sites.md, permissions.md "Org users").

## Owns

- `models.py`: `Site` (tenancy `org`; status live, locked or deleted; `OrgScopedManager`), `SiteAssignment` (tenancy `org`; one row per user and site, table `sites_assignment`), `SiteFuelCvOverride` (tenancy `org`; today's `site_fuel_cv_overrides`, table `sites_fuel_cv_override`: a site's own net and gross calorific value for one fuel and unit, unique per site, fuel and unit).
- `cv_overrides.py`: `cv_override_for(site_id, fuel, unit)`, the shape `ghg.calc.calculate(..., cv_override=)` takes, which entry pricing passes for Q1 only; `merged_overrides(site_ids)` for energy intensity (the later site wins, intensity.md E3). Read in the caller's org scope. The writes and the settings screen's reads live in `intensity` (`intensity.set_fuel_cv_override`, `clear_fuel_cv_override`, `save_fuel_cv_settings`).
- `limits.py`: the plan limits (premium 20, pro 10, basic 5), `site_limit` (the org's own limit wins; 0 means no limit), `live_count`, `over_limit`.
- `access.py`: who reaches which site (`reaches_all_sites`, `assigned_site_ids`, `reachable_sites`) and `site_gate`, the screen a signed-in user lands on first (`ok`, `no_assign`, `site_locked`, `lock_sites`, checked in today's order).
- `fields.py`: the site form checks, with today's messages and their order.
- `operations.py`: `sites.create`, `sites.update`, `sites.delete`, `sites.lock`, `sites.unlock`, `sites.set_facility_area`.
- `api.py`: `GET /api/v1/sites/list?month&year` (each site's GHG `completion` and `emission` per scope key `1`, `2`, `3`, `3-ghg` from `ghg.site_summary`, and `entryPage` for someone other than the org admin with exactly one site), `GET /sites/org/{org_id}` (staff), `GET /sites/{id}/facility_area`, `GET /sites/access` (gate, pending lock, the org admin to contact).
- Migration `0002_row_security`: the RLS policies and the same-org foreign keys `(org_id, site_id)` and `(org_id, user_id)` on `sites_assignment`. `0003_fuel_cv_override` creates `sites_fuel_cv_override`; `0004_fuel_cv_override_row_security` gives it RLS and the same-org foreign key `(org_id, site_id)`.

## Invariants

- Org side: the org admin creates, edits, deletes and locks; an owner or manager may while the org has no org admin (the FIX in `_platform/auth-and-permissions.md` on shared user and site routes; the same rule as editing the org profile). Staff need their `organizations.*` grant, name the org, and act in it through `scoped(current().acting_in(org_id))`.
- Staff other than Super Admin have every site write held for Super Admin approval (202, `approvals.holds`, M6); the hold's own lookup comes before the site lookup for delete, lock and unlock. Unlock is staff only.
- The limit is checked with the org row locked `FOR NO KEY UPDATE` (so foreign-key inserts aren't blocked), so two saves can't both pass it. Create answers "Please upgrade to add more." at the limit, before any approval hold. Unlock refuses at the limit.
- An org admin over the limit must lock exactly `live - limit` sites at once; staff lock one at a time. Locked sites stay listed for the org admin and staff and drop out of everyone's reach.
- Delete is a soft delete and never checks status. It soft-deletes the site's undeleted GHG entries in the same transaction; the audit row's `before._meta` counts them (`ghg_entries_deleted`). Deleting an org marks its sites deleted.
- Unlock with maker-checker off catches the site up: rejected entries (and the Q17s of rejected Q4s) are deleted with audit rows, the rest approved (setting.ts:51).
- An assignment, or a calorific value, can only join rows of the same org; the database refuses anything else.
- A calorific value changes energy only, never an emission. Saved entries keep the energy they were saved with.
- Every write audits with module `organization`, object type `sites` and the site's id, summary `"<Added|Updated|Locked|Unlocked> site <name>"` or `"Deleted site <name> and its data"`.
- Not yet built: ESG submissions and snapshots on delete and unlock arrive with their modules.

## Tests

`tests/test_sites_operations.py`, `tests/test_sites_access.py`, `tests/test_sites_permissions.py` (the sites rows of the permission matrix), `tests/test_org_users.py` (site assignments), `tests/test_cv_overrides.py`, `tests/test_tenant_isolation.py`.
