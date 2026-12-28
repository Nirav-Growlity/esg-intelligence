# agents

Outside AI agents (an MCP client such as Claude) acting for a person: sign-in and tokens, the MCP endpoint, and the proposals a person confirms (ADR 0025). The built-in document reader (`documents`, ADR 0037) proposes into the same queue. New in the rebuild; today's app has no outside agents.

## Owns

- `models.py`: `AgentAccess` (`agents_access`, kind `org`, two per-org switches: `enabled` for outside agents, off by default, and `documents_enabled` for the document reader, on by default) and `PendingAction` (`agents_pending_action`, kind `org`, one proposed operation with its input, preview, person, agent and status).
- `builtin.py`: the built-in agent's client id and name. It holds no token and never signs in.
- `idp.py`: allauth's OAuth server (`allauth.idp.oidc`) under `/identity/`. `IdpAdapter` sets the issuer to `APP_URL` and allows only the `/mcp` and `/api/v1/` resources. `AgentAuthorizationView` refuses staff, login as, users with no org, orgs with agents off, and accounts that fail the live checks, then sends consent to the SPA (`/agent-consent`). Every IdP view runs in the auth scope. The device flow is not mounted.
- `auth.py`: `token_principal` checks a bearer token (resource, scope, live checks, the switch) and returns an agent `Principal`; `AgentTokenAuth` and `agent_or_session()` for the allowlisted read routes. `agents_enabled` is the one check of both switches: the reader also needs the org's `ai_assistant` feature, so never read `documents_enabled` on its own. A request with a bearer header never falls back to the session.
- `mcp.py`: `/mcp`, stateless JSON-RPC over POST, and `/.well-known/oauth-protected-resource`. Read tools call the same Ninja views as the API, with the API's range checks redone (`_bounded`), since a direct call skips them; propose tools call `submit`. `get_form_fields` is the one to fill a form with: `get_form` holds every factor and can pass 100k tokens alone (ADR 0037). The rate limit runs before the request's transaction opens.
- `operations.py`: `agents.propose` (the only operation an agent saves), `agents.confirm`, `agents.edit`, `agents.reject` (each takes many ids and returns an outcome per proposal) and `agents.set_access` (staff `organizations.update`).
- `api.py` (session only, under `/api/v1/agents/`): `actions` (the queue; an org admin sees the org's, others their own), `consent` (the client and scopes of a signed authorize request, for the consent screen) and `access/{org_id}` (staff `organizations.view`).
- `checks.py`: `check --deploy` refuses production without `AGENT_SIGNING_KEY`.
- `tasks.py`: `agents.expire_actions`, hourly.
- `urls.py`: `/mcp`, the well-known documents and the IdP.

## Invariants

- An agent never saves a change. `operations.run_operation` refuses every save from an agent principal or scope except `agents.propose`; `tests/test_agents_tokens.py` pins that set, the proposable set and the token route allowlist.
- An operation is proposable only when it sets `agent_proposable`. A proposal is checked by a dry run as the person and stores that preview, and its input camelCase (`_canonical`), so the description and the changed-since check always see the entry it names. Agents can't attach files; the document reader's proposal carries its file as `attachment_key`, which only the server sets.
- Proposals are idempotent per (client, person, key): the same input returns the stored proposal, a different input is refused (409).
- Only the person a proposal acts for confirms or edits it; an org admin may also reject it. An agent can't confirm, edit or reject.
- Confirm runs the stored operation as the person, with the agent's client id and the proposal id (as `request_id`) in the scope, so its audit row names both. An update or delete fails if the entry changed since the proposal. Expiry is judged by the database clock.
- Every decision is audited, including expiry and failure. Turning a switch off stops proposing and confirming for that kind of agent, and leaves the other's proposals in the same bulk confirm to go on; pending proposals stay listed until they expire or are rejected.
- Tokens are opaque, last 1 hour (refresh 30 days, rotated), and are bound to one resource. A password change ends them (allauth's user hash), and every request reruns the live session checks.

## Tests

`tests/test_agents_actions.py` (propose, confirm, edit, reject, expiry, changes since, the switch), `tests/test_agents_tokens.py` (bearer checks, the pinned sets, no session fallback), `tests/test_agents_mcp.py` (the MCP protocol and the M10 done test: an agent fills a month, nothing saves until the person confirms, and the audit shows both), `tests/test_agents_sign_in.py` (the PKCE and CIMD flow, refusals).
