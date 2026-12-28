# Design rules

The craft bar for every screen, component, style and animation in this app. The owner set these rules, and they sit on top of the look the ADRs settle: ADR 0002 (brand blue `#4186f3`, the Growlity logo, shadcn on Base UI), ADR 0023 (Inter, the layered sidebar shell), ADR 0028 (8px controls, one ease-out, weight 500 at most), ADR 0029 (sign-in pages, the colour logo) and ADR 0039 (the staff panel: pages read first and edited in place, a list beside its open item). Where a rule names a value, the value lives in `src/index.css` or a `components/ui` file. Use the token, never a copy of its number.

A UI change is **done** when it passes every rule below. Run the checklist at the end before showing the change.

## 1. Foundations

**Use the design system.** Every colour, radius, shadow, spacing step, font weight and easing comes from a token or a registry component: `bg-card`, `rounded-md`, `shadow-lg`, `ease-out`, `<Button>`, `<Tabs>`. A one-off hex value, pixel size or `cubic-bezier` in a screen is a missing token. Add the token to `src/index.css` with a comment saying why, or reuse the nearest one.

**Same hue for every shade.** Tints and shades of a colour keep its hue and move only lightness and chroma, so a blue family stays blue and doesn't drift toward purple or teal. Build scrims, overlays and tinted shadows from the brand hue in `oklch` (hue 259 for brand blue), not from pure black or a neighbouring Tailwind colour.

**Highlights stand out.** The one thing that matters on a surface (the selected row, the lead series, the primary action, the active tab) gets a clear difference in colour, weight or elevation from its peers. If you have to look twice to find it, it isn't highlighted.

**Shadows take the colour beneath them.** On a neutral page, the token shadows (`shadow-sm`, `shadow-md`, `shadow-lg`) are right. On a coloured or photographic surface, tint the same token toward that surface's hue (for example `shadow-lg shadow-blue-950/30`). A grey shadow on a blue or green ground reads as dirt.

## 2. Layout

**Few alignment lines.** Elements share edges. A screen with one left edge, one right edge and one centre axis reads as calm; every new indent or offset adds a line the eye has to track. Before adding padding or a nested container, align to an edge that already exists.

**Nothing scrolls sideways unless it has to.** The page never scrolls horizontally at any width from 360px up. Wide tables scroll inside their own container, and motion stays inside the viewport: shakes, slides and scales sit inside an `overflow-hidden` parent or within the page gutter.

**Full screens use `svh`.** Anything sized to the viewport uses `min-h-svh` or `h-svh` (and `svh` padding), never `vh` or `h-screen`, so mobile browser bars don't push content off screen.

**Button text wraps.** Labels are never clipped, truncated or allowed to push their button wider than its container. A button may grow taller to fit a translated label. `whitespace-nowrap` belongs on short inline links, never on buttons.

## 3. Type and copy

**No thin, small text.** Text under 14px uses weight 400 or 500 and a contrast of at least 4.5:1. Weights 100 to 300 never appear, and muted text never goes below `text-xs`.

**Urgency lives in the words.** A destructive, expiring or blocking state says so in text ("Link expired", "Deletes 42 entries", "Locked until approval"). Colour and icons reinforce the words; they never carry the meaning alone.

**No help text.** Titles, labels, buttons, and empty and error messages only (root `AGENTS.md`). The teaching an empty state does, the fix an error gives and the reason a button is disabled are those empty and error messages; they stay one short line.

## 4. Interaction patterns

**Focus ring always.** Every interactive element shows a visible focus ring for keyboard focus (`focus-visible:ring-*` from the registry). Restyle it if needed, but never remove it with `outline-none` alone.

**Press feedback.** Buttons scale to 0.97 on press (`button.tsx` does this). Other pressable surfaces (cards that open, list rows that select) get the same scale or a background change.

**Button to progress.** A submit button becomes its own progress state while it works: the spinner sits inside it, at the same size, with a working label ("Signing in…"). Never swap it for a separate loader elsewhere.

**Hold to confirm.** A really destructive delete (an organisation, a user, a site with data, a published factor set) needs a press-and-hold of about 1 s with visible fill progress on the button. Releasing early cancels. Everyday deletes (one draft entry) stay a single click with undo or a dialog.

**Pill glide.** The selected pill or indicator of tabs, segmented controls and toggle groups glides to the new choice (`tabs.tsx` uses Base UI's `Tabs.Indicator`). It never jumps.

**Toggle squash.** A switch knob stretches by about 12% along its travel while moving, then settles back to round.

**Origin-aware menus.** Menus, popovers, selects and tooltips grow from their trigger (`origin-(--transform-origin)`) and shrink back into it on close.

**Search expand.** A collapsed search is an icon button that expands in place into the field, keeping its left edge. It collapses back when empty and blurred.

**Skeleton handoff.** A skeleton matches the layout of the content it stands for (same rows, heights and gaps). The real content fades in over it without shifting anything.

**Rubber band.** Dragging or scrolling past a boundary resists and springs back, rather than stopping dead.

## 5. Motion

### Speed and smoothness

- Animations hold at least 24 fps on a mid-range laptop. Animate only `transform` (`translate`, `scale`, `rotate`) and `opacity`. Animate `width` or `height` only on small elements. Leave `filter`, `blur` and `box-shadow` static on large or full-screen layers.
- Dropdowns, menus and popovers open in 150 to 250 ms.
- Exits run about 20% shorter than their entrances (a 250 ms open closes in about 200 ms).
- Don't tween while held: while the user drags or holds, the element follows the pointer directly; easing applies only after release.

### Easing

- Entrances and exits use `ease-out` (the `--ease-out` token).
- Movement from one place to another (a pill gliding, a panel sliding, a card reordering) uses `ease-in-out` (the `--ease-in-out` token). A panel that pushes the page (the sidebar) uses `ease-drawer`, which covers less ground per frame.
- No spring bounce or overshoot in everyday UI. Reserve it for rare moments of delight, and never on forms, tables or navigation.
- Objects that travel a long way follow a gentle arc (offset the path on both axes), not a straight line.

### Choreography

- Popovers and dialogs start at 0.95 scale and grow to 1, from their trigger.
- Things transition in from their trigger and out back to it.
- List rows enter with a 30 ms stagger, capped at about 10 rows so long lists don't crawl.
- Details stagger as they settle: a card's title arrives first, then its figures, then its secondary text, each a beat (30 to 60 ms) apart.
- Old and new states overlap. A crossfade puts the new layer over the old one, and the old stays whole beneath it until the new is opaque. Nothing fades to a blank gap in between.
- Overlapping elements fade as a group: fade the parent, not each child, so nothing ghosts through another.
- Shared objects that appear in two places (a row becoming a dialog, a tab pill, a thumbnail opening) keep one identity: the same Motion `layoutId` or view-transition name, so they morph instead of cutting.
- Icons that swap (copy to check, play to pause) crossfade with a slight scale and blur, about 0.8 scale and 4px blur on the outgoing icon.
- Reveals and colour changes use a mask (a clip-path or mask-image sweep), not a hard cut or a full-layer fade.
- Success is confirmed with a single short pulse (a scale of about 1.04, or a ring expanding once) on the thing that succeeded.

### Gradients

Every gradient is eased: give it several stops along a curve (for example opacity 1, 0.74, 0.54, 0.38, 0.25, 0.15, 0.08, 0.03, 0), never two stops in a straight ramp, which leaves a visible band. The sign-in scrim in `src/index.css` is the reference.

### Reduced motion

With `prefers-reduced-motion: reduce`, every animation and transition collapses to its end state (the global rule in `src/index.css`), slideshows hold their first frame, and view transitions are skipped. Code that animates in JavaScript checks the media query itself.

## 6. Usability

**Main action in the same spot.** The primary action sits in the same place on every screen of a kind: page actions at the top right of the page header, dialog actions at the bottom right of the footer, form actions at the end of the form. A page that is edited in place, filled in by sections or worked through in steps keeps its next action in the bar at the foot of the window (`components/admin/page-bar.tsx`), with what is unsaved or missing at its left. People find it by position before they read it.

**Labels above inputs.** Every field has a visible label above it. Placeholders show an example format at most; they never replace the label, which disappears as soon as the user types.

**Errors explain the fix.** An error says what to do, not only what went wrong: "Enter a date after 1 Jan 2024", not "Invalid date". It sits next to the field it is about, and the field is marked invalid.

**Preserve scroll position.** Going back to a list, closing a dialog or drawer, saving, or refetching leaves the user where they were: the same scroll position, the same expanded row, the same filters.

**Show progress in multi-step flows.** A flow with more than one step shows where the user is and what is left ("Step 2 of 4", with the step names). Finished steps can be revisited without losing what was entered.

**Make selected states obvious.** A selected item differs by more than a faint colour shift: a filled background, a check, a stronger weight or an indicator, so it reads at a glance and in grayscale.

**Separate destructive actions.** Delete, remove and revoke never sit next to the primary action. Put them at the opposite end of the row, in a separate section ("Danger zone"), or in an overflow menu, styled as destructive.

**Use empty space to teach.** An empty state says what will appear there and offers the action that fills it ("No sites yet" with an "Add site" button). It never shows a blank table.

**Explain disabled buttons.** A disabled button says why it can't be used, next to it or in a tooltip on hover and focus (wrap the button so it can take focus). Where possible, keep the button enabled and explain on press instead.

**Readable line length.** Running text stays between 45 and 75 characters per line (`max-width: 65ch`). Wide screens get wider layouts, not wider paragraphs.

**Expand the same element.** Details open in place: the row expands, the card grows or the chip becomes the panel. Avoid jumping to a different spot on the page, and keep the element's identity so the eye can follow it.

**Fitts's law.** Frequent and important targets are large and close to where the pointer or thumb already is. Targets are at least 32px on desktop and 44px on touch, with the hit area extended beyond small icons. Related actions sit together, and screen edges and corners are used for persistent controls.

**Hick's law.** Fewer choices at once means faster decisions. Show one primary action per view, give sensible defaults, group secondary options, and reveal advanced ones progressively (a menu, a "More" section) instead of laying everything out at once.

## Checklist

Before showing a UI change, confirm each line for every screen and component it touches:

1. Tokens and registry components only; no one-off values.
2. Each colour family keeps one hue; scrims and tints are built from the brand hue.
3. The one important thing per surface stands out.
4. Shadows on coloured or photo surfaces are tinted.
5. Few alignment lines; edges are shared.
6. No sideways scroll from 360px up, motion included.
7. Viewport sizing uses `svh`.
8. Button labels wrap and are never clipped.
9. No text under 14px is thin or low-contrast.
10. Urgent states say so in words.
11. The focus ring is visible on every interactive element.
12. Buttons scale to 0.97 on press; submit buttons show progress in place.
13. Important deletes are hold to confirm.
14. Pills glide, knobs squash, menus grow from their trigger, search expands in place.
15. Skeletons match their content and hand off without a shift.
16. Only transform and opacity animate on large layers; motion holds 24 fps or more.
17. Dropdowns run 150 to 250 ms; exits are about 20% shorter than entrances.
18. Entrances ease out, movement eases in and out, nothing bounces, long moves follow arcs.
19. Popovers start at 0.95 and come from and return to their trigger.
20. Rows stagger 30 ms; details stagger as they settle.
21. Old and new states overlap; groups fade as one; shared objects keep one identity.
22. Icons crossfade with scale and blur; reveals use masks; success pulses once.
23. Gradients are eased.
24. Reduced motion is respected.
25. The main action is in its usual spot; destructive actions are set apart.
26. Every input has a label above it.
27. Errors say how to fix them, next to the field.
28. Scroll position, expanded rows and filters survive back, close, save and refetch.
29. Multi-step flows show the current step and what's left.
30. Selected states read at a glance, in grayscale too.
31. Empty states say what goes there and offer the action.
32. Disabled buttons say why.
33. Running text stays within 45 to 75 characters per line.
34. Details expand in place from the element itself.
35. Targets are at least 32px (44px on touch); frequent ones are big and near.
36. One primary action per view; secondary options are grouped or disclosed progressively.
