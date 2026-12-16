# orgs

The tenant record and its feature matrix (organizations.md, permissions.md "Feature flags").

## Owns

- `models.py`: `Organization` (the tenant; `TenantManager`), `FeatureAccess` (one saved state per catalog key per org; `OrgScopedManager`).
- `features.py`: the feature catalog (`CATALOG`, `KEYS`), effective state, plan presets (`plan_presets`), the per-role filter (`for_role`), saved rows merged with plan defaults (`org_states`, `editable_states`), `validate`, `save` (replaces every row), `scope3_from`.
- `operations.py`: `orgs.create`, `orgs.update`, `orgs.delete`, `orgs.change_measurement_year`.
- `api.py`: `GET /orgs/list` (staff), `GET /orgs/{id}`, `GET /orgs/features` (own effective states), `GET /orgs/feature-matrix` (staff editor).

## Invariants

- Staff write an org only after the permission check, inside `scoped(current().acting_in(org_id))`, so RLS sees the target org and the audit row is filed there. Staff reads use platform scope, also after the check.
- Deleting an org marks every site it still has deleted. `country` and `state` are ISO codes (ADR 0012); the org list search also matches country names.
- Plan-derived keys (`decarbonization`, `supplier_assessment.text_translation`, `kpi_monitoring`, `reports.kpi`) follow the plan on every read and save; only a custom plan keeps a chosen value.
- A non-custom plan always gets its preset; a custom plan needs a full, valid matrix. `scope_3_selection` is derived from the saved matrix when staff save.
- Login as never edits the org, not even for Super Admin. Staff other than Super Admin have update and delete held for Super Admin approval (202, `approvals.holds`); create is never held.
- Every write audits with module `organization`, object type `organizations`, summary `"<Created|Updated|Deleted> organization <name>"` (updates add ` · ` and the changed fields).
- Not yet built: logo, framework rows, Super Admin notifications, ISIC sector list and lock.

## Tests

`tests/test_features.py`, `tests/test_orgs_operations.py`, `tests/test_orgs_api.py`, `tests/test_orgs_permissions.py` (the organizations rows of the permission matrix).
