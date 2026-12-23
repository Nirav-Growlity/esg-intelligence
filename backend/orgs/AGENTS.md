# orgs

The tenant record and its feature matrix (organizations.md, permissions.md "Feature flags").

## Owns

- `models.py`: `Organization` (the tenant; `TenantManager`), `FeatureAccess` (one saved state per catalog key per org; `OrgScopedManager`).
- `features.py`: the feature catalog (`CATALOG`, `KEYS`), effective state, plan presets (`plan_presets`), the per-role filter (`for_role`), saved rows merged with plan defaults (`org_states`, `editable_states`), `validate`, `save` (replaces every row), `scope3_from`.
- `classification.py`, `isic.json`: the ISIC sectors, sub-sectors and industries (from today's `isic_classification.json`), older sector names mapped onto them (`resolve`), and `follows_isic`.
- `operations.py`: `orgs.create`, `orgs.update` (both multipart: `payload` JSON plus an optional `file`, the logo), `orgs.delete`, `orgs.change_measurement_year`, `orgs.replace_logo` (the org admin's own logo, upload).
- `logo.py`: today's logo checks (companyLogoPolicy.ts, companyLogoValidation.ts) on Pillow, SVG drawn by Gotenberg (ADR 0024); object keys, signed links, `saved_png` for reports, and the after-commit put and delete.
- `api.py`: `GET /orgs/list` (staff), `GET /orgs/{id}`, `GET /orgs/{id}/logo` (302 to a signed link), `POST /orgs/check_logo` (the check without saving, staff and org admins), `GET /orgs/classifications` (the ISIC lists of the forms, and the older sectors no section replaces, marked `legacy`), `GET /orgs/features` (own effective states), `GET /orgs/feature-matrix` (staff editor).

## Invariants

- Staff write an org only after the permission check, inside `scoped(current().acting_in(org_id))`, so RLS sees the target org and the audit row is filed there. Staff reads use platform scope, also after the check.
- Deleting an org marks every site it still has deleted. `country` and `state` are ISO codes (ADR 0012); the org list search also matches country names.
- Plan-derived keys (`decarbonization`, `supplier_assessment.text_translation`, `kpi_monitoring`, `reports.kpi`) follow the plan on every read and save; only a custom plan keeps a chosen value.
- A non-custom plan always gets its preset; a custom plan needs a full, valid matrix. `scope_3_selection` is derived from the saved matrix when staff save.
- Login as never edits the org, not even for Super Admin. Staff other than Super Admin have update and delete held for Super Admin approval (202, `approvals.holds`); create is never held.
- Every write audits with module `organization`, object type `organizations`, summary `"<Created|Updated|Deleted> organization <name>"` (updates add ` · ` and the changed fields).
- `company_image` holds an object key `organizations/<code>/images/<ms>_<uuid>_<name>` with no environment prefix (each environment has its own bucket). Imported `<env>/organizations/<code>/images/` keys count as the org's own. A key outside the org's folder (an `https://` link, another org) is never fetched, signed or deleted, and staff can't save over it without first removing it (400).
- A logo is checked inside `execute` (an SVG needs Gotenberg, the one allowed HTTP call there); SVG and WebP are stored as the checked PNG. The new object is put and the replaced one deleted only after commit; a failed put points the row back at the previous key, audited, so it never names a missing file. The row is updated on the condition that `company_image` still holds what was read, so two saves never orphan a file (409).
- A held logo change stores its file under `organizations/<code>/pending/` and the request's `file`; approve replays it through `orgs.update`, reject and approve delete it.
- An org created by Admin or Admin User tells every active Super Admin (`admin.organization.changed`, `notifications.producers`).
- A save stores the sector and sub-sector by their listed ISIC name, mapping older values first, and refuses a pair the list doesn't nest. The industry is only required, as today. Once all three follow the list, the org's own users can't change them (403); staff can.
- Not yet built: framework rows.

## Tests

`tests/test_features.py`, `tests/test_orgs_operations.py`, `tests/test_orgs_api.py`, `tests/test_orgs_classification.py`, `tests/test_orgs_permissions.py` (the organizations rows of the permission matrix), `tests/test_orgs_logo.py` (the logo check, real Gotenberg for SVG), `tests/test_orgs_logo_api.py` (logo routes, held logo, in-memory storage).
