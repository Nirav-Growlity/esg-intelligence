# 0025 Agent layer: OAuth server, MCP endpoint, pending actions, UI SDK

- Status: accepted; amended by ADR 0038
- Date: 2026-12-18
- Decided by: the owner, before M10
- Settles: the M10 open items in `docs/adr/README.md` (allauth's OAuth provider or django-oauth-toolkit, UI SDK as a shadcn base, MCP auth details) and the carried item on agent tokens for the forms API. Amends ADR 0001 (agent tokens row) and ADR 0002 (A2). New behaviour with no counterpart in today's app (`_platform/ai-features.md` has no outside agents), so it overrides nothing in the specs.

## Context

- `AGENTS.md`: platform agents never write directly. An agent's write becomes a pending action that a person confirms, and agent tokens can't call write operations, enforced on the server.
- django-allauth 65.23 (already in the stack) ships an OAuth 2.1 / OIDC provider (`allauth.idp.oidc`) with PKCE, Client ID Metadata Documents (CIMD), dynamic client registration (DCR), RFC 8707 resources, opaque access tokens that a password change invalidates, and a Ninja token auth helper. django-oauth-toolkit 3.4.2 does not list Django 6.1.
- MCP clients find the authorization server through protected-resource metadata (RFC 9728) and identify themselves with CIMD or DCR. The MCP Python SDK brings Starlette and its own session model; the tools here are a thin layer over the operation registry.
- UI SDK (`@ui-sdk/react`) is still in beta (0.1.0-beta.25). Its registry components are unstyled, and its agent Bridge lets an in-page agent drive the UI.
- `ghg` form validate is a POST that only reads, so a block keyed on the HTTP method would be wrong.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| OAuth server | **allauth IdP** | One auth library; sessions, MFA and the token user share one source; newer than DOT |
| | django-oauth-toolkit | Mature; a second auth stack; no Django 6.1 listing |
| MCP endpoint | **Own stateless JSON-RPC view** | About 300 lines; no new dependency; Streamable HTTP with JSON responses only |
| | MCP Python SDK | Full protocol; Starlette and session state beside Django |
| Client identity | **CIMD only, DCR off** | No registration table to abuse; clients must publish a metadata URL |
| | CIMD and DCR | Wider client support; open registration needs rate limits and cleanup |
| UI SDK | **New M10 screens only, Bridge never** | Tries it where it can't break existing screens; two component sources for a while |
| | Whole app now | One base; a beta under every screen |
| | Not yet | No change; the question returns later |

## Decision

1. **allauth's IdP replaces django-oauth-toolkit.** It is mounted at `/identity/`, with discovery at `/.well-known/oauth-authorization-server` (RFC 8414) and the issuer `APP_URL`. Scopes: `ghg:read` (default) and `ghg:propose`. The access token lives 1 hour; the refresh token lives 30 days and rotates. CIMD only, from hosts in `AGENT_CLIENT_HOSTS`; DCR and the device flow are off. Tokens name their resource (`{APP_URL}/mcp` or `{APP_URL}/api/v1/`), and any other resource is refused. `AGENT_SIGNING_KEY` signs ID tokens, so every process uses one key; `check --deploy` refuses production without it, and with DEBUG on a key is made per process on first use.
2. **Who may authorize.** A signed-in person of an organization whose outside agents are on. Staff, impersonation, users without an organization and accounts that fail the live session checks (ADR 0011) are refused. Consent is an SPA screen (`/agent-consent`). It names the agent and scopes only from the server's reading of the IdP's signed request (`GET /api/v1/agents/consent`), never from the address, and posts the request back to the IdP as a plain form. Sign-in may return only to `/identity/o/authorize?…`.
3. **The per-organization switch** is its own table, `agents.AgentAccess`, off by default. Staff with `organizations.update` toggle it on the admin organization screen through `agents.set_access`, which applies at once and is audited. It is not a feature-matrix key, because that matrix mirrors today's presets and is replaced as a whole.
4. **A token principal is an agent actor.** `run_operation` refuses every saving run when the actor or the transaction scope is an agent, unless the operation sets `agent_may_save`. Only `agents.propose` sets it, and a test pins that set. The block keys on the operation registry, never on the HTTP method. Bearer tokens never fall back to the session, and a token reaches only an allowlisted set of read routes (sites list, scope questions, entries, form config, form validate), pinned by a test.
5. **Pending actions.** An operation marked `agent_proposable` (`ghg.create_entry`, `update_entry`, `delete_entry`, `skip_entry`) can be proposed. Proposing dry-runs it as the person and stores the input, the preview and a summary. The input is stored camelCase whatever keys the agent used. Each proposal needs an idempotency key per client and person; replaying the same key returns the stored proposal, and a different input under the same key is refused. Agents can't attach Supporting Documents. Proposals expire after 7 days, judged by the database clock and swept hourly, each expiry audited. Only the person a proposal acts for confirms or edits it; an org admin may also reject it. Confirm runs the real operation as that person with the agent's client id in the scope, so the audit row shows the person, the agent and the proposal id as the request id. An update or delete whose entry changed since the proposal fails rather than overwriting; confirm locks the entry (with its Q4/Q17 partner) before comparing. Bulk confirm and reject return an outcome per proposal.
6. **MCP endpoint** at `/mcp`: stateless JSON-RPC over POST (`initialize`, `ping`, `tools/list`, `tools/call`), 401 with `resource_metadata` without a valid token, metadata at `/.well-known/oauth-protected-resource`, 120 calls a minute per token, counted outside the request's transaction. Tool arguments get the same range checks as the API's query parameters, and a bad argument is a tool error, never a 500. Tools: list sites, questions, form, validate, list entries, list proposals, and a preview and propose tool per proposable operation. Read tools call the same views as the API.
7. **UI SDK** (`@ui-sdk/react` and `@ui-sdk/core`, pinned exactly) supplies button, checkbox and dialog behaviour for the new M10 screens only, styled with the app's existing class recipes (ADR 0002, 0023). Existing screens keep Base UI. The Bridge is never imported. Moving the whole app is a later milestone's decision.

## Consequences

- The stack table names the allauth IdP instead of django-oauth-toolkit, and UI SDK for M10 screens.
- The audit log gains `agent_client_id`, filled by the trigger from the scope (`app.agent_client_id`); the log screens show "via <agent>".
- `DatabaseCache` `MAX_ENTRIES` rises to 10,000, since MCP rate limits share the cache with sign-in limits.
- New environment variables: `AGENT_SIGNING_KEY`, `AGENT_CLIENT_HOSTS`.
- The SPA shows "Agent proposals" in the organization navigation only when the organization's switch is on.
