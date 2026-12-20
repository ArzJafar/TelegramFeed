# Phase 1 — UI/UX Redesign: Completion Report

*Date: 2026-12-20 · Branch: `feature/telegramfeed-next`*

Scope: presentation-only v2 shell, design system, command palette, toast, digest integration,
and feed-view integration. No backend/API/DB/worker changes. The feed-card/media rebuild and
media pipeline fix remain Phase 2 and were not started.

## Implemented

- **v2 shell**: 76px `AppRail`, sticky `TopBar` (search opens palette, direction/theme toggles,
  no page title), sticky `DigestPanel` (hidden <1180), `MobileTabBar` (≤720), and a three-region
  grid shell in `App.vue`. Guest routes (`/login`, `/setup`) render standalone without the shell;
  `/telegram-setup` is authenticated and its full-page wrapper was removed so it fits the shell.
- **Design system**: canonical `src/styles/tf.css` (adapted from the reference), logical CSS
  properties, focus rings, reduced motion, pre-paint theme/direction, and a numeric
  `surface-50…950` scale mapped through Tailwind so legacy `surface-*` classes resolve. Fixed
  `--line` and added `--accent-hover`/`--danger` tokens.
- **CommandPalette**: native `<dialog>`, global Ctrl/Cmd+K, 250ms debounced `/search` plus
  channel jump results, Arrow/Enter/Esc, backdrop close, focus management, empty-result text.
- **Toast**: single `aria-live` toast (1.6s), wired to bookmark/remove and API errors.
- **DigestPanel**: unread total from `/feed?is_read=false&page_size=1`, top channels from the
  latest 50 unread (24h filter with fallback), catch-up to oldest unread with focus, shortcuts,
  and a clearly labeled page-scoped mark-all-read.
- **FeedView integration**: removed the old rail/top/digest/full-page wrapper and the duplicate
  rail; now calls `fetchFeed`, adds a filter bar (همه/خواندهنشده/نشان‌شده) with counts, loading
  skeletons, error/empty states, pagination sentinel/button, keyboard shortcuts (`j/k/e/b/o`,
  `/`), palette post/channel selection, and pending-post scroll/focus. `MessageCard` gained
  `tabindex`, `data-feed-card`, and `data-feed-key`.
- **Fixes**: old rail removed, feed actually loads (previous mount did not call `fetchFeed`),
  97px logo/duplicate rail gone, legacy surface classes resolved, TelegramSetup wrapper fixed.

## Files

Added: `components/shell/{CommandPalette,Toast}.vue`, `composables/{useToast,useFeedShortcuts}.ts`,
`utils/format.ts`, `styles/tf.css`, `stores/ui.ts`, shell components (`AppRail`, `TopBar`,
`DigestPanel`, `MobileTabBar`).

Modified: `index.html`, `App.vue`, `main.ts`, `styles.css`, `tailwind.config.js`,
`pages/FeedView.vue`, `pages/TelegramSetupView.vue`, `stores/feed.ts`,
`components/MessageCard.vue`.

Deleted: `components/Sidebar.vue`, `components/TopBar.vue` (replaced by the shell versions).

Committed: `scripts/ui-check.mjs`, `scripts/ui-functional.mjs` (read `TF_USERNAME`/`TF_PASSWORD`
from the environment; require `playwright-core`) and `shots/`.

Removed at the user's request: the temporary mockup HTML and the `tmp tf.css` reference; the
mockup deletion is included here and the tmp directory is not tracked.

## Verification

- `npm run build` and `npx vue-tsc --noEmit`: pass.
- `npm run lint`: 0 errors, 473 warnings (warnings only).
- `npm run test`: 11/11 pass (RichText, MessageCard).
- `scripts/ui-check.mjs`: 6/6 viewport cases pass — `light-rtl-1440`, `dark-rtl-1440`,
  `light-ltr-1440`, `dark-ltr-1100`, `dark-rtl-390`, `guest-login-1440`. All authenticated
  cases: 50 cards, one rail, zero old rail, zero large SVGs, no horizontal scroll, correct
  panel/tabbar visibility, palette opens/focuses/2→4 results/closes, theme+direction toggles
  persist, zero console/page errors. Guest case: standalone login, no shell/rail/panel/tabbar,
  expected `/auth/me` 401s ignored.
- `scripts/ui-functional.mjs`: pass — catch-up focuses the first (oldest) unread card, unread
  segment active, “همه” resets, palette opens/focuses/lists/closes, channel selection updates
  the URL and loads cards, no errors.
- Backend: full suite 48 passed, 1 skipped, 1 failed. The failure is a pre-existing asyncio
  loop-isolation issue in `test_worker_lifecycle` when run in the full suite; that test passes
  in isolation with the venv `bin` on `PATH`, and `test_pg_integration` passes. No backend
  files were changed by Phase 1.
- Screenshots: `frontend/shots/{light-rtl-1440,dark-rtl-1440,light-ltr-1440,dark-ltr-1100,dark-rtl-390,guest-login-1440,functional-catchup}.png`.
  The agent has no image-input capability, so screenshots are provided for human review; this
  report does **not** claim visual acceptance. DOM/computed-style/geometry checks passed.

## Deviations / limitations

- Feed card/media UI remains the existing card; the mockup card rebuild is Phase 2.
- Mark-all-read is page-scoped and explicitly labeled (no bulk endpoint; no backend changes).
- Digest top channels derive from the latest 50 unread posts; no new digest endpoint was added
  because Phase 1 forbids backend/API changes.
- Old list/settings screens retain their dark surface ramp; full restyle is later (Phase 2/4).
- Login/setup remain standalone until the auth-shell phase.
- The media pipeline issue is unchanged (Phase 2).

## Next

Wait for an explicit `"next"` before starting Phase 2 (feed/media rebuild). No push, merge, or
`main` modification was performed.