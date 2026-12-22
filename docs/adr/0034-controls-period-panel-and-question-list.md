# 0034 Raised controls, the period panel and the question list

- Status: accepted
- Date: 2026-12-22
- Decided by: the owner; the period panel and the question list were each picked from working mockups
- Overrides: the look of buttons, selects, fields, tabs and segmented controls in ADR 0023 and ADR 0028 (the 8px controls and heights stay); the layout, not the choices, of the filters in `dashboard.md` S1 and of the month and year pickers; the scope tabs, side menu and bottom bar layout of the entry page in `entries.md` (SideNav, MenuNav, AssessmentFooterV2). Changes no figure, rule, permission or stored value.

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Controls | What is pressed is raised (outline buttons, the chosen segment, a select standing on its own); what holds a value is sunken (fields, the selects among them, the document area, the segmented track). The colours and shadows are tokens in `src/index.css`, so every screen has them | One look that says what a control does, everywhere at once |
| Dropdowns | A select opens under its button and turns upward only when there is no room below | With the chosen item lined up over the button, a late month opened upward |
| Searchable lists | A long list (fuels, countries, airports) is a button like any other select, with the search box inside the list. The choice itself can't be edited as text | The owner's request; a half-edited choice looked like a value |
| Period panel | One button says the whole period and opens a panel with everything that changes it (`PeriodPanel`). The dashboard's holds CY, FY or Timeframe, a grid of years and the baseline; the GHG report's, the measurement year and From and To; Measure, Calculate and approvals, a grid of months; Intensity Metrics and Operational Data, a grid of years | Four labelled controls became two buttons, the same on every screen |
| Baseline | A switch in the panel. On, it compares with the year before until another year is picked; off compares with nothing | One press for the usual comparison |
| Months | Later months of this year are shown but can't be picked. Nothing changes until a month is picked, so a year alone changes nothing | The grid keeps its shape, and the page loads once instead of twice |
| Dashboard PDF | The export is an icon button beside the period, named "Export as PDF" for screen readers and on hover | The row stays short |
| Question list | On the entry page, every scope is a section of one list beside the form, with its answered count; one section is open at a time. It folds into a button that names the open question and opens the same list, and the browser remembers the choice. Below 1024px the page always has the button | Overview when wanted, full width for the form when not |
| Long scopes | Only the open scope's rows scroll, so the other scopes stay in sight. A button at the foot says how many rows are further down and goes there, then back to the top. In the list and on its jump button a GHG Protocol category goes by its name alone, without "Category N:"; the form's title, the breadcrumb and the bottom bar keep the number | Picked by the owner from eight working mockups; 15 categories and their methodologies took too much scrolling |
| Scopes | Opening a scope's section shows its questions and no longer goes to the scope's landing question | The list shows where to go, so the jump isn't needed |
| Bottom bar | The emission total in two lines, with labelled Previous and Next beside it. They walk the scope as before and stop at its ends | The owner's request |
| Button names | "Skip, Next Question" for Skip & Next, and "Save → Dec 2026", with the month it opens, for Save & Continue. Both work as before; when that month is in the future, the save goes through and the page stays | The owner's request (2026-12-22); the button says where it goes |

## Not changed

- The years, months, sites and baselines on offer, the fallbacks for a link with another period, and the addresses.
- Hidden and locked scopes and questions, the ticks, the answered counts and the methodologies under a category.
