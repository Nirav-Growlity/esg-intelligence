# 0039 Customer workspace for staff

- Status: accepted
- Date: 2026-12-24
- Decided by: the owner, from three clickable directions (customer workspace, tools by task, work queue)
- Overrides: ADR 0023 G2 (the admin sidebar's "More" group), G3 (the breadcrumb as plain organization and section) and G4 (the palette as navigation only); ADR 0033 where the admin sidebar is unchanged; ADR 0035 where the staff logs keep their filter bar. All of it for the admin panel only. Layouts in the specs for `/admin` pages. Who may do what, held changes, approvals, factor publishing, limits, stored values and operations are unchanged.

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Customer page | One organization has one address, `/admin/organization/<id>`, with Overview, Details, Plan and features, Sites, Users, Requests, History and AI agents. Sites, Users, Requests and History ask for the permission their old page did. Overview, Details, Plan and AI agents open to read with `organizations.view`, which is what the server asks for that data; the old edit page asked for `organizations.update`, and changing anything still does | Everything about a customer was spread over five pages and dialogs |
| Sidebar | The same entries in the same order, without "More". The customer that is open is folded out under Organizations and stays there on other pages, with a switcher that keeps the section | Staff move between a few customers all day |
| Header | The breadcrumb leads back: organization, factor question and create pages show each step above them as a link | Pages now lie deeper than their section |
| Palette | In the admin panel Ctrl/⌘K also finds organizations and users, limited to what the person may list | The fastest way to a customer |
| Editing | Details and plan are read first. Edit turns one block into fields in place. One bar counts the unsaved changes of all blocks, reviews them before and after with an undo per change, and saves them together as the one update operation. Leaving asks first | Reading is far more common than editing, and half an edit no longer gets lost |
| Approvals | Change and access requests in one list (Waiting, Active access, History) with the open request beside it: the customer's plan, limits and latest changes in view. After a decision the next one opens; J and K step. Reject can be pressed without a note and then asks for it; the note is as required as before. Staff who don't decide keep Access Requests | Deciding needed the customer page open in another tab |
| Emission factors | An overview lists the open drafts of every method and year first, then every question with its published revision. A question has its own page, and its draft three: Edit, Check and approve, Publish. The two-person rule is the server's, as in ADR 0013 | Publishing is a sequence by two people, and the old panel showed all of it at once |
| Role Management | Every person beside every permission in one grid. One bar saves all changed people, each with the existing operation, one after the other; anyone refused is named and keeps their edits | Access is compared between people more than read for one |
| Dashboard | For a Super Admin the newest waiting requests, and for staff who see organizations the plans that end within 60 days or ended in the last 30, above the latest additions and the sign-in log | What needs someone comes first |
| Staff logs | Filters are added one at a time from a menu and shown as chips. The table, its pages and exports stay | Eleven fields stood above every log |
| New data | Reads only: `GET /factors/overview`, and `orgId` on the lists of change and access requests. Each checks the permission of the page it serves | The pages need nothing else |
| Old addresses | `/admin/emission-factors?question=`, `/admin/approvals?tab=access` and `/admin/organization/<id>/sites` lead to the same place as before | Mails, notifications and bookmarks |
| Contrast | White on the brand blue (3.54:1), amber badges in light (3.79:1) and the bell's count in dark (2.91:1) stay as they are, below the 4.5:1 of `DESIGN.md`. The owner was shown the figures and kept the colours | They are the app's shared tokens, not this redesign's |
