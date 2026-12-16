# 0010 Sign-in, invitations and sessions

- Status: accepted
- Date: 2026-12-14
- Decided by: owner
- Overrides: the sign-in, "remember me", reset-link and "Login Credentials" mail behaviour in `docs/spec/accounts.md` and `docs/spec/notifications.md`

## Context

Today a new user gets a "Login Credentials" mail that contains their password in plain text (`notifications.md`, `src/utils/send-mail.tsx:242`). "Remember me" off gives a browser-session cookie with a 1-day session; on gives 30 days. Reset links last 300 s. Password is the only way to sign in. The owner wants a different flow for the rebuild, so this is a deliberate change of behaviour, not a port.

## Decision

### Invitation: users choose their own password

1. Creating a user (M1 user management) never sets or mails a password. The account starts as **invited** and gets a "Set your password" mail with a single-use link, valid **72 hours**.
2. The link opens a set-password page: new password and confirmation, the same 8–128 character rule as today.
3. On success the account becomes active and the user is sent to **the sign-in page**, not signed in. They sign in with their email and the new password.
4. An expired or used link shows an expired-link message. An admin can resend the invite, and "forgot password" also works for an invited account.
5. An invited account cannot sign in with a password or a code until it has set a password.

### Forgotten password

Same page and same return to sign-in. The link is single-use, valid **1 hour**, and a newer link cancels older ones. Today's rules stay: the reply never reveals whether the email exists, and a second request within 3 minutes sends no new mail.

### Two ways to sign in

The sign-in page offers both:

- **Email and password.**
- **Email code:** the user enters their email and receives a **6-digit code**, valid **10 minutes**, and the code stops working after **5 wrong tries**. Requesting a code never reveals whether the email exists. Codes are for active accounts only (rule 5 above).

### "Keep me signed in"

The checkbox applies to both ways of signing in.

| | Session ends |
|---|---|
| Ticked | After **7 days without activity**. Each signed-in request moves the end to 7 days from now. With activity there is no upper limit. |
| Not ticked | When the browser closes, or **1 day** after sign-in, whichever comes first (as today) |

### Secure by default (AGENTS.md exception 1)

- The cookie is HttpOnly, Secure and SameSite=Lax. The session key rotates at sign-in.
- Setting or resetting a password signs out every other session of that user.
- Deactivated or deleted users cannot sign in by either method (today they get a session, `accounts.md` sign-in rule 2).
- Sign-in, code and reset requests are rate-limited per email and per IP.
- Links are stored hashed; codes stay on the server for their 10 minutes (see the amendment). The audit log records neither.

### Mails

The "Login Credentials" mail is replaced by "Set your password". A new "Your sign-in code" mail is added. Both use the existing mail layout and translations (C1).

## Options considered

| Question | Options | Choice |
|---|---|---|
| Not ticked | Browser close or 1 day; browser close only; no checkbox, always kept | Browser close or 1 day |
| Link validity | Invite 72 h / reset 1 h; invite 24 h / reset 5 min; invite 7 days / reset 1 h | Invite 72 h, reset 1 h |
| Email code | 6 digits, 10 min, 5 tries, active accounts only; the same but open to invited accounts; allauth defaults (6 characters, 3 min, 3 tries) | 6 digits, 10 min, 5 tries, active accounts only |

## Why

No password travels by mail. Users who tick the box stay signed in while they use the product, and an idle week signs them out. The email code gives a way in without a password, and keeping it to active accounts means every account goes through the invitation step. django-allauth headless (ADR 0005 D2) already provides password sign-in, login by code, password reset, "remember me" and rate limits. M1 configures it to these numbers and its adapter (6-digit codes, the 1-day cap when the box is not ticked). The invitation is the only part added on top, built on the same single-use link mechanism.

## Amendment, M1 (2026-12-14, owner)

Invite and reset links are stored as SHA-256 hashes, so a copy of the database can't be used to set someone's password. Email codes are kept the way django-allauth keeps them: in the server-side session record, for their 10 minutes and their 5 tries, never sent to the browser or written to the audit log. Hashing them too would mean replacing allauth's login-by-code flow for little gain, given the short lifetime and the attempt limit.
