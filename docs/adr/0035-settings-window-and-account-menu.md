# 0035 Settings window and account menu

- Status: accepted
- Date: 2026-12-22
- Decided by: the owner, from previews of three or four versions of each part
- Overrides: ADR 0023 and 0033 for where the account, theme and language controls sit; `settings` layouts in the specs (tabs, one long form, separate Measurement Details tab, users table). Permissions, validation, stored values and operations are unchanged.

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Account menu | A picture (initials) at the right of the header, in both panels. Its menu holds theme (Light, Dark, System), language, Manage Profile, Account Settings and Sign out or Stop Impersonating. The sidebar footer, the theme button and the language button are gone. The `theme_switch` and `translation` features hide or lock their rows as before | The owner's request |
| Settings | A large window over the page the person was on, with a list: You (Profile), then the organization's sections. Closing or one Back returns to that page as it was, a half-filled form included | The work underneath is not lost |
| Addresses | `/setting/<section>` still opens each section, alone when it comes from a link or a new tab. `/setting/measurement-details` leads to Organization and `/user/setting` to Profile. Inside the app the window's place is kept in the history entry, and the address bar shows the section's address | Old links keep working, and the log's filters stay out of the page underneath |
| Session check | When the server can't be reached or answers with a server error, the last session and feature answer stands. A signed-out answer still signs out | Opening Settings re-runs the check, and an error screen would take the form behind it |
| Organization | Plain text in three groups, Company, Address and Business; one opens for editing at a time. A field the server refuses in a closed group opens that group. The logo and the measurement year save on their own | Reading is far more common than editing |
| Measurement year | A row in Organization instead of its own tab. Still its own operation, for the org admin alone | One setting didn't need a page |
| Operational Data | A tile per figure with last year's value and the change, opened to edit. A save sends that figure with the currency and unit; the others keep their stored value. No change is shown between two currencies or units | The figures are read and compared more than typed |
| Sites & Users | Sites as cards; the chosen one shows its people, with Add and Remove for the org admin. A change is made to the person's site list as the server holds it at that moment. A new user starts with the chosen site filled in | Who works where is visible at once |
| Activity Logs | A list with the chosen change beside it, in Settings and on `/audit-logs`; the drawer where there is no room for both. Filters, quick views, export and archive are unchanged; in Settings, Back closes the window instead of undoing a filter. The staff logs keep their table | Moving through changes no longer opens and closes a drawer |
| Profile | One card: name edited in place, password behind Change. The admin panel's profile page uses the same card | |
