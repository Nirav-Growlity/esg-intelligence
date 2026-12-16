# 0011 Tenancy, database roles and the audit trigger

- Status: accepted
- Date: 2026-12-14
- Decided by: M1 build, within AGENTS.md "Tenant isolation in three layers" and the M0 review items
- Overrides: nothing (no behaviour change)

## Context

AGENTS.md requires RLS on `org_id`, org-scoped managers and a permission check in every operation, and an append-only audit log enforced by the database. The M0 review found that every database user was the Postgres superuser, which bypasses RLS, and that GET endpoints did not set the org for RLS. Sign-in must find a user by email before any org is known, and staff read across orgs.

## Decision

**Two database roles.** `esg_owner` owns the schema and runs migrations. `esg_app` serves requests with SELECT, INSERT, UPDATE and DELETE only, granted after every migrate (`tenancy/apps.py`); append-only tables also lose UPDATE, DELETE and TRUNCATE. Neither is a superuser or has BYPASSRLS, and every RLS table uses `FORCE ROW LEVEL SECURITY`, so the owner is filtered too. `scripts/db/init-roles.sh` creates both in Docker; tests create them in Testcontainers and run every test as `esg_app`.

**One scope per transaction.** `ATOMIC_REQUESTS` wraps each view in a transaction. `tenancy.scope` sets transaction-local settings with `set_config(..., true)`: `app.scope`, `app.org_id`, `app.user_id`, `app.actor_kind`, `app.impersonator_id`, `app.request_id`. Policies read them through SQL functions (`app_org_id()` and the rest). A context variable mirrors them for Python code. Scope kinds:

| Scope | Used by | Sees |
|---|---|---|
| none | default, public operations | nothing org-scoped |
| org | a signed-in client, or staff after `acting_in(org_id)` | that org's rows; writes only there |
| platform | staff, only after their permission check | every org's rows, read-only; writes name one org with `acting_in` |
| auth | allauth views and session loading | users (read and update) and organizations (read) |

**Every model declares its kind** (`tenancy: ClassVar[Kind]`, or `TENANCY_THIRD_PARTY` in settings): `org` (`org_id` NOT NULL, standard policies), `tenant` (the organizations table), `identity` (users and sign-in data; visible to the user, their org, and platform or auth scope; child tables use an EXISTS on the user), `platform`, `global`. The cross-org test fails on any model without a kind and on any isolated table without a row factory.

**One org per user, on the user row**, as today. A membership table protected by RLS would need the org before the user could be found. A user row carries `org`, a client `role` and an optional `platform_role`.

**The audit trigger, not the writer, fills the actor.** A BEFORE INSERT trigger copies actor, actor kind, impersonator, org and request id from the scope, so no code can file a row as someone else or under another org. UPDATE, DELETE and TRUNCATE raise. `run_operation` refuses a save that wrote no audit record.

**Live checks on every request.** The Ninja `auth=` class checks CSRF before the body is read, loads the session's user under the auth scope, ends the session (401 `session_ended`, with a `reason`) when the user, org or subscription is gone, then sets the request's scope. Today a polled status endpoint does this; here no request can act between polls.

## Why

RLS then holds even if Python code forgets a filter, and the manager layer makes intent visible and returns nothing when no scope is set. Keeping writes to one named org in platform scope means a staff bug can read too much but never write into the wrong org. The trigger makes the audit actor a database fact rather than a convention.
