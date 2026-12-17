# 0023 Modernized shell and surfaces

- Status: accepted
- Date: 2026-12-16
- Overrides: ADR 0002 A3 (font) and A8 (main navigation), and the surface tokens behind A1. Everything else in ADR 0002 stands: brand blue `#4186f3`, the Growlity logo, shadcn on Base UI, lucide, ECharts, Motion + GSAP, full width, compact density, light and dark.

## Context

After M8 the owner asked for the UI to look and feel like a full 2026 SaaS platform. A research pass compared current data-heavy products (Linear, Vercel, Stripe, Attio, Watershed) and the component sources that work with shadcn on Base UI. The owner chose to modernize within the brand rather than refine in place or redesign, approved a preview of the shell and dashboard in light and dark (not committed), and declined the 21st.dev MCP.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| G1 | Font | Helvetica (A3) / Inter / Geist | **Inter**, self-hosted from `@fontsource-variable/inter` (OFL), with the Noto fonts kept for hi, ja and zh | Helvetica renders as Arial on Windows, where most users are. Inter has tabular figures for data screens. Geist now reads as generic. |
| G2 | Main navigation | Top bar (A8) / collapsible sidebar | **Collapsible sidebar** from the shadcn Base UI registry: icons when collapsed, a sheet on phones, the state remembered per browser. The items, order, gates and badges are the ones `docs/spec/navigation.md` and the layouts already apply; a locked Reports shows its lock as the icon, and the approvals count becomes a dot, so both survive collapse. | Leaves room for the page, matches current products, and the gates stay in one place. |
| G3 | Header | Top bar links / breadcrumb | **Sidebar trigger, a breadcrumb of organization and section, the command palette trigger** | The section is visible when the sidebar is collapsed. |
| G4 | Command palette | none / cmdk / Base UI Autocomplete in a Dialog | **Base UI Autocomplete in a Dialog**, opened with Ctrl/⌘K, listing exactly the links the sidebar shows | Navigation only; it can't show what the sidebar hides. cmdk pulls Radix in and has had no release for 18 months. |
| G5 | Surfaces | flat (A1) / layered | **Layered**: the page and sidebar on a dim layer, content on a raised panel with soft borders; blue only for state and actions; browser surfaces (selection, scrollbars, caret, focus) themed | Hierarchy without heavier borders or shadows. |
| G6 | Loading and empty states | spinners / skeletons | **Skeletons shaped like the final layout, one Empty style** (the existing `TableSkeleton`, `TableMessage`, `DeadEnd` and `DashboardSkeleton`), kept for screens built or touched from now on | Pages don't jump when data arrives. |

## Not adopted

- 21st.dev MCP, Magic UI, Aceternity, Tremor, Kibo UI's Radix build: Radix-era or marketing components, or a second chart engine.
- A sidebar list of sites: it would load the site list on every page and needs the site list's lock and role rules; it is new behaviour, left for a later decision.
- A data grid library (Dice UI or ReUI): considered for factors, audit and entry lists; not part of this change.
