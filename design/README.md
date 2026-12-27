# TelegramFeed — Phase 1 UI/UX redesign

**Status: Phase 1 complete — inventory, before captures, and three design directions. The redesign is not implemented yet; implementation waits for the chosen direction.**

Branch: `redesign`, created from clean `main` at `979329e`. No commits. No tracked application source, backend, database, or Docker volume has been changed.

Start with [`INVENTORY.md`](INVENTORY.md) for the full feature, route, shortcut, state, API and defect inventory, and [`PHASE1_UIUX_REDESIGN_PLAN.md`](../docs/PHASE1_UIUX_REDESIGN_PLAN.md) for the agreed plan.

---

## 1. Deliverables

| Path | What it is |
|---|---|
| [`before/`](before/) | **96 before screenshots**: 8 screens (`feed`, `channels`, `categories`, `sync`, `settings`, `telegram-setup`, `login`, `setup`) × `fa-rtl` / `en-ltr` × light / dark × 1440 / 768 / 390 px; plus [`before/states/`](before/states/) with 13 state captures (unread filter, channel filter, empty bookmarks, palette results/empty, lightbox across locales/themes) and [`before/report.json`](before/report.json) (0 horizontal-overflow failures). |
| [`directions/`](directions/) | Three standalone static HTML directions built from one shared set of real synced posts, avatars, media and self-hosted fonts. |
| [`directions/a-reading-room.html`](directions/a-reading-room.html) | **Direction A — «اتاق مطالعه» / A calm Persian reading room.** Recommended. |
| [`directions/b-front-page.html`](directions/b-front-page.html) | **Direction B — «صفحهٔ اول» / editorial front page.** |
| [`directions/c-channel-board.html`](directions/c-channel-board.html) | **Direction C — «تختهٔ کانال‌ها» / channel-column board.** |
| [`directions/assets/`](directions/assets/) | Shared 17 real posts/channels/categories (`posts.js`), saved media/avatars, self-hosted OFL fonts with `fonts.css`, favicon. |
| [`directions/shots/`](directions/shots/) | **24 final PNG previews**: A/B/C × desktop light/dark, tablet 768, phone light/dark, reader at desktop and phone, search at desktop. Recaptured from the final mockup code. |
| [`../frontend/scripts/before-screenshots.mjs`](../frontend/scripts/before-screenshots.mjs) | Playwright harness that produced the before captures. |
| [`../frontend/scripts/verify-design-directions.mjs`](../frontend/scripts/verify-design-directions.mjs) | Playwright interaction and width-sweep verifier for all three directions (**259 checks, 0 failed**). |

These files are all untracked Phase 1 artifacts. The two scripts live under `frontend/scripts/` only so they can resolve the existing Playwright dependency; they do not load in or alter the application.

---

## 2. How to view the directions

The static server is currently running at `http://127.0.0.1:4173/` from `design/directions/`. To restart it from the repo root:

```bash
python3 -m http.server 4173 --bind 127.0.0.1 --directory design/directions
```

Open:

- A: `http://127.0.0.1:4173/a-reading-room.html`
- B: `http://127.0.0.1:4173/b-front-page.html`
- C: `http://127.0.0.1:4173/c-channel-board.html`

Useful deep links for review:

- **A:** `?theme=dark` (also persists across reloads), `?post=3:117240` to select a timeline post, `?post=3:117240&reader=1` on phone widths to open its reader page.
- **B:** `?theme=dark`, `?dialog=search`, `?sheet=4:310189` (article sheet).
- **C:** `?theme=dark`, `?dialog=search`, `?post=3:117240` (reader sheet).

All three are static demonstrations on a 17-post subset. They make no backend requests, load no external assets, and do not change the live app. Theme, filters, search, reader, bookmark/read toggles, keyboard shortcuts, toasts and empty states are local mockup behaviour. Unread/bookmark flags are mockup state, not database state.

---

## 3. The three directions

### A — «اتاق مطالعه» / A calm Persian reading room **(recommended)**

- **Layout:** desktop RTL three columns — channels/folders sidebar (~272 px) | compact timeline (~404 px) | reader, measure capped around 68ch. Tablet (≤1180 px) keeps timeline + reader; the sidebar moves to a drawer. Phone (≤700 px) is a single timeline column with the reader as a full page and a four-item bottom bar.
- **Type:** Estedad for UI, **Lalezar** for the brand/wordmark, **Noto Naskh Arabic** for long-form reading, all self-hosted.
- **Palette:** warm paper/ink neutrals with Persian turquoise (`#0B7A75` light / `#4FC7BD` dark); amber is used only for bookmarks.
- **Why this one:** it is the most faithful to a reading tool: low chrome, one clear reading surface, comfortable Persian line length, explicit hierarchy between timeline and article, and clean behaviour at every breakpoint. It fixes the permanent digest clutter by moving utility/status into contextual, dismissible areas (drawer, compact header actions, reader) rather than a fixed rail of cards. It also gives the clearest path to implementing all ten defects without changing product scope. The phone reader is a real page with a back action, not a cramped sheet.
- **Trade-offs:** less visually expressive than B's front page and less channel-oriented than C's board. That is intentional for a feed reader; B/C differences can still be borrowed in selected details.

### B — «صفحهٔ اول» / editorial front page

- **Layout:** broadsheet masthead and topic tabs; a lead story and a two-column “more” list with load-more; a right rail with channels, latest items and digest; articles open in a sheet dialog. Phone uses a channel picker, stacked lead + list, bottom bar and sheets.
- **Type:** Lalezar display + Estedad UI; warm cream/ink with a pomegranate accent.
- **Strength:** strongest sense of editorial discovery and hierarchy; good for a mixed feed where the top story should dominate.
- **Trade-offs:** the lead/2-column list is less efficient for scanning many chronological posts; reading happens in a dialog rather than a persistent pane; more chrome per screen than A.

### C — «تختهٔ کانال‌ها» / channel-column board

- **Layout:** slim 84 px icon rail, horizontal channel columns (Linuxor / Digiato / Varzesh3 in RTL order) on a board, category segmented filter, local channel tabs on phone, focused reader sheet, command-style search palette.
- **Type:** Vazirmatn UI + Estedad reading text; cool lilac/pale-blue surfaces with lapis accent (`#2d4fa3` light / `#7fa6ff` dark).
- **Strength:** makes channel comparison and parallel scanning immediate; strong identity; best if the product is primarily a per-channel monitor.
- **Trade-offs:** narrow text columns are less comfortable for long Persian posts; cross-channel chronological reading is secondary; the board is busier than A and requires more horizontal scanning. On phone it reduces to one active channel column, which works but hides cross-channel context.

**Recommendation: start implementation from Direction A.** It best satisfies the planned “calm Persian reading room” direction, gives the most scalable responsive structure, and keeps the product’s existing feed/admin capabilities intact while giving every piece of content a clear place. The final choice is yours; the mockups are intentionally distinct enough that picking B or C is a real direction change, not a theme swap.

---

## 4. What was verified

| Check | Result |
|---|---|
| Frontend baseline before changes (`typecheck`, `lint`, Vitest, production build) | Passed; existing suite has 24 tests. |
| Before screenshot capture harness | 96 full-page screens + 13 state captures; 0 horizontal-overflow failures; report in `design/before/report.json`. |
| Direction verifier (`frontend/scripts/verify-design-directions.mjs`) | **259 passed, 0 failed** after the final code edits. Covers A/B/C desktop and phone interactions: timeline/channel/category filtering, selected-post state, search open/type/arrows/Enter/Esc, bookmark and read toggles, reader/sheet/dialog open-close and focus restoration, scroll preservation, theme persistence across reload, zero external requests, zero console/page errors, keyboard shortcuts, and width sweeps at 360 light/dark, 768 light/dark and 1280 light/dark for no horizontal overflow. |
| Final screenshots | 24 recaptured from the final mockup files, including A's corrected 768 tablet layout; no console/page errors, no external requests, no horizontal overflow. |
| Working tree | `git status` shows only untracked `design/` and the two helper scripts under `frontend/scripts/`; `git diff` is empty. |

The direction mockups were also visually inspected at desktop, tablet and phone sizes in light and dark themes. They are **not** an implementation and have not been connected to the real API.

---

## 5. Data provenance and caveats

- A fresh local Compose stack was initialized for Phase 1 (`db`, `tgfeed`, `api`, `worker`); no pre-existing TelegramFeed database volume existed and **no volumes were reset or deleted**. The stack was left running.
- Categories (`فناوری`, `خواندنی‌ها`, `روزمره`) and channel-category assignments were seeded through the real API and are **synthetic**. Channels, posts, avatars and media came from real public Telegram sources synced by the running worker (62 posts at capture time); the three direction mockups use a selected 17-post subset from Linuxor, Digiato and Varzesh3.
- Stored `sent_at` values in the live environment ran about 11 hours ahead of the UTC wall clock, which makes fresh posts appear as “just now” in the existing app. The mockups use explicit fixed Persian display dates/times, so they do not reproduce that artifact.
- **`Linuxor ?`** is the real channel title returned by live `t.me/s/linuxor` HTML and tgfeed RSS; the `?` is present in the source data. It is not a frontend encoding bug, and the redesign must not rewrite stored titles. The mockups keep it and isolate mixed-direction text with bidi handling.
- The before screenshots therefore show the **seeded fresh-stack** state, not a pre-existing user database or customer data.
- All mockup fonts, media, avatars and scripts are local to `design/directions/`; no external font/CDN requests are used.

---

## 6. Next step

Waiting for the user to choose **A**, **B** or **C** before implementation begins. Once chosen, implementation will follow the planned token/i18n/accessibility/responsive contract in `docs/PHASE1_UIUX_REDESIGN_PLAN.md` and preserve the existing routes, API compatibility, shortcuts, states and all current capabilities recorded in [`INVENTORY.md`](INVENTORY.md).
