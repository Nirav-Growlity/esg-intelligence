# 0002 Look and feel (section A)

- Status: accepted
- Date: 2026-12-12

## Context

The new app needs a visual direction, a component base, and choices for brand, dark mode, icons, charts and motion. The owner compared previews of the same sample screen in each style: a GHG dashboard card, entry grid rows and a Q1 entry form, in `tmp/previews/section-a.html`, which is not committed. Today's app uses Helvetica, brand blue `#4186f3`, brand green `#3eac5c`, a gray-blue neutral scale, and light mode only.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| A1 | Visual direction | Close to today / same brand, refreshed / new design | **New design**: soft filled inputs, 14px cards, pill buttons, a quiet table header | The owner wants a new product feel. The palette comes from A3, not from the preview's green. |
| A2 | Component library | shadcn/ui on Base UI / on Radix / on React Aria; Mantine; Ant Design; HeroUI; Vercel UI SDK | **shadcn/ui on Base UI** (Base UI 1.9). UI SDK used for the M10 screens only, never its Bridge (ADR 0025). | Base UI has been shadcn's default since July 2026; Radix is now the legacy path. Mantine and Ant Design use their own CSS systems and fight Tailwind 4. The owner asked about UI SDK (Vercel + shadcn, Nov 2026). It is in beta, has no styled components, and is not yet a shadcn base. Its agent "Bridge" would also open a second way for agents to act, outside the operation layer, so it waits. |
| A3 | Primary colour | `#2e6fd8` (AA) / `#4186f3` / `#3eac5c` / `#0f6b5c` | **`#4186f3`**, today's blue | The owner's choice, for brand continuity. It contrasts 3.5:1 with white, below the AA 4.5:1 for text (see F3 in ADR 0007). |
| A3 | Font | Inter / IBM Plex Sans / Geist / Helvetica | **Helvetica** stack (`Helvetica, "Helvetica Neue", Arial, sans-serif`), with the Noto fonts today's app ships for hi, ja and zh | Matches today. It is a system font, so Windows shows Arial. |
| A3 | Corners and density | | **Compact**, with the new design's own corners: cards 14px, inputs 10px, pill buttons | Data screens need rows. |
| A4 | Dark mode | From day one / later | **From day one** | Every colour is a light/dark token pair from M0, which avoids today's dark-mode retrofit backlog. |
| A5 | Icons | lucide / Tabler / Phosphor | **lucide** (lucide-react 1.91) | shadcn's default and already used today. Phosphor has had no release in 19 months. |
| A6 | Charts | ECharts / ECharts + shadcn Charts / Recharts / AG Charts / visx | **ECharts only** (6.1), with our own theme generated from the design tokens (light and dark) | One engine for screens and server-rendered report images (M8). The owner asked for better-looking charts; the custom theme provides that, rather than a second library. Nivo is dropped (no release in 18 months). |
| A7 | Motion | CSS only / Motion / Motion + GSAP / GSAP | **Motion + GSAP**, with tw-animate-css for simple transitions | The owner's choice. Motion (v15, MIT) handles component and layout animation. GSAP is for timeline-heavy pieces. GSAP is free but uses Webflow's proprietary "no charge" licence, which can be revoked and bans competing no-code tools. Our product is not one, so it is acceptable. Use GSAP only where Motion can't do the job. |
| A8 | Main navigation (added in M1) | Top bar / left sidebar | **Top bar**, as in today's app, with the menus and order from `docs/spec/navigation.md` | The owner's choice, for continuity with today's app. |
| A9 | Page width (added after M1) | Centred max width / full width | **Full width**: the top bar and pages span the screen with 16/24/32px side padding; forms stop at `max-w-4xl` | The owner's choice, like Vercel's dashboard. Tables use the space; long forms stay readable. |
| A10 | Building blocks (added after M1) | Hand-built where convenient / shadcn registry only | **shadcn registry components**, added with the CLI and composed; never hand-built equivalents | The owner's choice. Local edits to `components/ui` are listed in `frontend/AGENTS.md`. |
