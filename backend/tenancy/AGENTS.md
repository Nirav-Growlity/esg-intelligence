# tenancy

Tenant isolation for every other app (ADR 0011). No models of its own.

## Owns

- `scope.py`: `Scope` (who acts, in which org; kind `none`, `org`, `platform`, `auth`, `import` for the legacy import or `archive` for the audit archive command, both run as the schema owner, ADRs 0026 and 0027), `activate`, `scoped`, `current`, `reset`. A scope is a context variable plus transaction-local Postgres settings (`app.scope`, `app.org_id`, `app.user_id`, `app.actor_kind`, `app.impersonator_id`, `app.request_id`, `app.agent_client_id`) that RLS policies and the audit trigger read.
- `kinds.py`: every model's isolation kind (`org`, `tenant`, `identity`, `person`, `platform`, `global`), declared as `tenancy: ClassVar[Kind]` on the model or in `settings.TENANCY_THIRD_PARTY`.
- `managers.py`: `OrgScopedManager` (org models), `PersonScopedManager` (person models), `TenantManager` (organizations), `identity_filter` (users).
- `rls.py`: `org_policies(table)`, `person_policies(table)` and `policies(table, {...})` for RLS migrations.
- `migrations/0001_scope_functions.py`: the SQL functions policies call (`app_org_id()` and the rest).
- `apps.py`: after every migrate, grants the app role DML on all tables and revokes UPDATE, DELETE and TRUNCATE on `append_only` models.
- `middleware.py`: every request starts and ends with no scope.

## Scopes

| Kind | Sees | Writes |
|---|---|---|
| none | nothing org-scoped | nothing org-scoped |
| org | one org's rows | that org's rows |
| platform | every org's rows; staff only, after their permission check | users with no org only; for an org, switch with `current().acting_in(org_id)` |
| auth | users and organizations (sign-in, session loading) | users |
| import | as org, for the org it names | audit rows that keep their own actor, org and time; honoured only for the table's owner (the legacy import, ADR 0026) |
| archive | the audit tables, for the owner only | moves a registered year of audit rows to `audit_log_archived` (`archive_audit_log`, ADR 0027) |

## Invariants

- A scope is transaction-local: `activate` and `scoped` refuse to run outside a transaction. Requests run under `ATOMIC_REQUESTS`.
- Every new model declares a kind, and every `org` or `identity` table gets a row factory in `tests/factories.py` (`ROW_IN_ORG`), a `person` table one in `ROW_OF_PERSON`. `tests/test_tenant_isolation.py` fails otherwise.
- An `org` table has `org_id` NOT NULL and an RLS migration of its own (`org_policies`), separate from the schema migration so `just mig-redo` can collapse the rest (ADR 0008).
- A bearer-token request runs with `actor_kind` `agent` and the token's client id; `operations.run_operation` refuses its saves from the scope alone (ADR 0025).
- Settings go through `set_config(name, %s, true)` with parameters, never string formatting.
- Platform scope never writes into an org; staff code names the org with `acting_in` after checking the staff permission.

## Tests

`tests/test_tenant_isolation.py`: every isolated table, read and update from another org and from no scope, as the app role.
