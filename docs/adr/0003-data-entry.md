# 0003 Data entry (section B)

- Status: accepted
- Date: 2026-12-12

## Context

GHG data is captured monthly per site through question forms (Q1–Q19, C1–C15) that are defined per form year and served by the forms API (M3). Bulk entry uses a grid. Today's app uses AG Grid Community without Enterprise features, Formik and react-hook-form, date-fns, and hard-coded `en-IN` or `en-US` number formats in about 50 places.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| B1 | Bulk entry grid | AG Grid Community / AG Grid Enterprise ($999 per developer) / TanStack Table v9 with own cells / RevoGrid / Handsontable / Glide | **TanStack Table v9 with our own editable cells** | Already in the stack, MIT, and styled with our design system. We write editing, keyboard navigation and paste ourselves. Glide is dropped: no stable React 19 release. |
| B2 | Forms | react-hook-form + Zod 4 / TanStack Form | **react-hook-form 7 + Zod 4** (`@hookform/resolvers`) | shadcn's form pieces are built for it. v8 is in beta; plan that migration. |
| B3 | Rendering question forms | Own renderer / RJSF (`@rjsf/shadcn`) / JSON Forms | **Own renderer on react-hook-form** | Our form structure files (proposal section 5.1) need context keys, units, per-year versions and dry-run results. A JSON Schema renderer would have to be bent to fit them. |
| B4 | Dates and financial years | date-fns v4 / Temporal + polyfill / Day.js | **date-fns 4** | Stable, with locales for all 14 languages. Temporal is not yet in stable Safari (27.3 beta). Revisit later. |
| B5 | Number display | Per user locale / Indian everywhere / international everywhere | **Per user locale**: `Intl.NumberFormat` with the user's language and region (en-IN gives 12,34,567) | Consistent and correct. Display only: stored values and rounding rules don't change. |
| B6 | File upload UI | Plain input with presigned upload / Uppy | **Uppy 6** (headless hooks, styled with shadcn), uploading to presigned URLs | The owner's choice. Resumable and multipart uploads for large evidence files. |
