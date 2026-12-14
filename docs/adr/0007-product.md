# 0007 Product (section F)

- Status: accepted
- Date: 2026-12-12

## Context

The name, the devices and browsers the app supports, and the accessibility bar it meets.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| F1 | Product name and brand assets | ESGtech.ai / ESG Intelligence / other | **Same as main-dev**: title "Growlity \| ESG Intelligence", the Growlity logo (`Growlity - Logo.svg` and the white variant) and the favicon, copied from main-dev | The owner's choice. Clients see the same brand. The owner will supply any other assets when they are needed. |
| F2 | Devices | Desktop only / desktop + tablet / full mobile | **Desktop and tablet, phone readable** | Full use from 1024px up. On phones, dashboards and approvals are readable and grids scroll sideways. |
| F3 | Accessibility | WCAG 2.2 AA / AA except brand colour / best effort | **Best effort** | The owner's choice. Keyboard access, labels, focus rings and screen-reader names are still done properly (Base UI provides most of them). There is no formal contrast target, so `#4186f3` is used as is (3.5:1 with white). We will make no AA claim to buyers. |
| F4 | Browsers | Last 2 versions of Chrome, Edge, Firefox, Safari / Chromium only | **Last 2 versions of Chrome, Edge, Firefox and Safari** | Used as the Vite build target and as the Playwright projects (Chromium, Firefox, WebKit). |
