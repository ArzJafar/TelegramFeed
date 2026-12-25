# TelegramFeed — Phase 1 UI/UX inventory

**Branch:** `redesign` (created from clean `main` at `979329e`, no commits yet)  
**Scope of this file:** everything the current frontend does today, recorded before any redesign implementation. The redesign must preserve these behaviours and API contracts while replacing the presentation layer.

Evidence base: all files under `frontend/src/`, `frontend/index.html`, `frontend/tailwind.config.js`, `frontend/package.json`, `docs/API_SPECIFICATION.md`, `docs/UI_UX_SPECIFICATION.md`, `docs/PHASE1_UIUX_REDESIGN_PLAN.md`, and the v1 FastAPI route/schema files. Live checks were run against the local Compose stack; see **§10 Data provenance**.

---

## 1. Routes and access guards

`src/router/index.ts` uses HTML5 history and a global `beforeEach` guard that calls `auth.loadMe()` once if the store is not initialized.

| Path | Name | Component | Guard | Notes |
|---|---|---|---|---|
| `/` | `feed` | `FeedView.vue` | `requiresAuth` | Main feed. Accepts `?channel=<id>&filter=unread\|bm`. |
| `/login` | `login` | `LoginView.vue` | `guestOnly` | Redirects to feed if already authenticated. |
| `/setup` | `setup` | `SetupView.vue` | `guestOnly` | Creates the first admin only while no user exists; API returns 403 afterwards. |
| `/telegram-setup` | `telegram-setup` | `TelegramSetupView.vue` | `requiresAuth` | Optional private-channel (MTProto) connection wizard. |
| `/channels` | `channels` | `ChannelsView.vue` | `requiresAuth` | Channels management. |
| `/categories` | `categories` | `CategoriesView.vue` | `requiresAuth` | Categories management. |
| `/sync` | `sync` | `SyncView.vue` | `requiresAuth` | Sync overview, recent jobs, reconcile all. |
| `/settings` | `settings` | `SettingsView.vue` | `requiresAuth` | Application settings key/value editor. |
| `/:pathMatch(.*)*` | — | redirect | — | Redirects to `/`. |

**Shell rendering (`App.vue`)**

- While `auth.initialized === false`: `<div class="boot" aria-busy="true">` (empty background, no spinner).
- Authenticated: `AppRail`, `<main>` (`TopBar` + `RouterView`), `DigestPanel`, `MobileTabBar`, `CommandPalette`, `Toast`.
- Guest: only `RouterView` (login / setup cards).
- `feed.loadDigest()` runs on mount and again whenever auth becomes true.
- No `/profile` route. `auth.logout()` and `auth.updateProfile()` exist in the store/client but **no UI calls them**. There is no logout button, profile form, or account menu.
- In `@media (max-width: 1180px)` the `DigestPanel` is hidden; at `max-width: 720px` the rail is hidden and the bottom tab bar appears. The static shell CSS lives in `src/styles/tf.css`; the app also imports `src/styles.css` first.

---

## 2. Application shell

### 2.1 `AppRail.vue` (desktop left rail; RTL means it sits at the inline-start side)

Items (icon-only with `aria-label` and `title`, 48px):
- `خوراک` → `{ name: 'feed' }`
- `نشان‌شده‌ها` → `{ name: 'feed', query: { filter: 'bm' } }`
- `کانال‌ها` → `/channels`
- `دسته‌ها` → `/categories`
- `همگام‌سازی` → `/sync`
- spacer
- `تنظیمات` → `/settings`

It has a text logo `tf`; it does **not** use the real channel/feed data. The active link uses `RouterLink active-class="on"` (not exact). `#navUn` unread badge is rendered inside **every** item when `unread > 0` (defect D1). `formatNumber` uses Persian digits only if `document.documentElement.dir === "rtl"`.

### 2.2 `TopBar.vue`

- Sticky bar with search button: icon + `جستجو در همهٔ پیام‌ها` + `Ctrl K`. Opens `ui.openPalette()`.
- Direction button: shows `EN` in RTL mode, `فا` in LTR mode. `ui.toggleDir()` flips `html.dir` and `html.lang` and stores `tf-dir`. It does **not** translate strings (defect D4).
- Theme button: shows `◐`, `aria-label="تغییر تم"`; `ui.toggleTheme()` toggles `data-theme` and stores `tf-theme`.
- No logout, account, sync indicator, or live theme menu.
- Visual style: translucent blurred sticky bar, pill search with shadow.

### 2.3 `DigestPanel.vue` (right rail on desktop; hidden ≤1180px)

Always rendered when authenticated; no dismiss/collapse. Contains:
1. **`مرور امروز`** card: large unread number (`۴۲px`), estimate `Math.round(unread * 0.7)` minutes, and `شروع مرور` when unread > 0. ETA is a hardcoded heuristic.
2. **`پرتحرک‌ترین کانال‌ها`** card: top 4 unread channels from the last 24h (falls back to all unread when none in 24h), with coloured proportional bars and counts.
3. **`میانبرها`** card: `J / K حرکت بین پست‌ها · E خوانده‌شد · B نشان‌کردن · O باز کردن در تلگرام`.
4. **`همه را علامت بزن`** card: button `خوانده‌شد` calls `markAllLoadedRead()` — marks only the currently loaded feed items read, then refetches feed and digest. Note says «این صفحه را می‌خواند.».
5. **`MediaRecoveryStatus`** card: always fetches `/media/backfill/status`; shows total/pending/processing/downloaded/failed+unavailable/retryable badges, last job timestamp and error. No manual trigger button in this component.

`catchUp()` calls `feed.goOldestUnread()` (sets `is_read=false`, sort `sent_at` ascending oldest-first, page 1, fetch, then sets `pendingPostKey` to the first result), shows toasts. Error toasts mix English: `"Couldn't save. Try again"`.

### 2.4 `MobileTabBar.vue` (≤720px; fixed bottom)

Links: `خوراک` → feed; `نشان‌ها` → feed?filter=bm; `کانال‌ها`; `تنظیمات`. Uses non-exact `active-class="on"`, so query variants can both highlight (same issue as rail). Labels only, no icons.

### 2.5 `Toast.vue`

Bottom-centre pill (`aria` not set on host, no `role="status"` in template; uses composable state). Toasts are messages such as `نشان شد`, `از نشان‌ها برداشته شد`, `۲ مورد در این صفحه خوانده شد`; some errors remain English.

### 2.6 `CommandPalette.vue` (global dialog)

- Global `Ctrl/Cmd+K` toggles. Opens native `<dialog>` via `showModal()`, clears query, focuses input.
- Input placeholder `جستجو یا پرش به کانال…`; `aria-label` set; no `role="combobox"` or `aria-activedescendant`.
- Empty query builds local channel results (up to 8; matches normalized title or username). Non-empty query additionally debounces 250 ms to `GET /search?q=<value>&page_size=20`, maps up to 10 posts to results.
- Normalization is Persian-aware (removes diacritics, unifies alef/yeh/kaf, removes ZWNJ, collapses whitespace).
- `ArrowDown`/`ArrowUp` move selection; `Enter` chooses; clicking a row chooses; backdrop click and native Esc close. No shortcut hint row, no group labels.
- Choosing a channel routes to `/` with `?channel=<id>`. Choosing a post routes to `/?channel=<channel_id>` and sets `feed.pendingPostKey`; `FeedView` then scrolls the matching `[data-feed-key]` into view, focuses it and clears the pending key (toast if not found).
- Loading text `در حال جستجو…`; empty text distinguishes empty query and no results (all Persian). Results are limited to the first page; no pagination inside the palette.

---

## 3. Page and component inventory

### 3.1 `FeedView.vue` — `/`

State/computed:
- `activeFilter`: derived from store: `bm` if `bookmarked===true`, `unread` if `is_read===false`, else `all`.
- `countLabel`: first load `در حال بارگذاری…`; otherwise `N پست` or `پستی یافت نشد` (Persian digits via `formatNumber`).
- Route watcher on `route.query.channel` and `route.query.filter`; first run and later changes call `feed.applyView(channel, filter)` unless store already matches. `applyView` resets both flags, sets `page=1`, `sort=-sent_at`, fetches.
- `applyFilter(filter)` calls `applyView`, then `router.replace` with `channel` and optional `filter=unread|bm` (no query for `all`), keeping URL shareable.
- When store error occurs and no items: alert empty-state panel with error text + `تلاش دوباره`.
- Empty state variants: bookmarks (`هنوز هیچ پستی نشان‌شده نیست`), unread (`همهٔ پست‌ها خوانده شده‌اند`), all (`خوراک خالی است`). Shows `حذف فیلترها` when a filter is active, otherwise `افزودن کانال` link to `/channels`.
- Loading state: 3 skeleton cards; no `role=status`.
- Feed list: `<MessageCard v-for>`, keyed `channel_id:message_id`.
- Infinite loading: `IntersectionObserver` on a sentinel with `rootMargin: 240px`, plus a `نمایش بیشتر` button and loading skeletons; end text `همهٔ پست‌ها را دیدید`. `page_size` default 50. No prefetch beyond `feed.page < feed.pages`.
- Handlers: bookmark → toast + `feed.toggleBookmark(post)` (fire-and-forget, refetch on success, errors swallowed); read → `feed.markRead(post, isRead)` (errors not surfaced); open Telegram → `window.open(tg_link, '_blank', 'noopener,noreferrer')`.

Limitations/defects: no post reader/detail view, cards are the only reading surface; whole card is `tabindex="0"` with interactive buttons inside; no explicit chips for channel/category/date/sort; route can only express channel + filter.

### 3.2 `MessageCard.vue`

Structure:
- Unread: accent bar on the inline-start edge, accent-tinted border, screen-reader text `Unread message.` (**English**).
- Header: `Avatar` (initials fallback, no channel image), channel title, category name badge (`Badge variant="info"`), English relative time (`timeAgo`), username line `@username` when present.
- Action buttons (36px, hover/focus-within reveal on desktop in `styles/tf.css` version; base Tailwind also exists):
  - bookmark toggle, `aria-pressed`, English labels `Add bookmark` / `Remove bookmark`, amber/yellow when on;
  - read toggle, `aria-pressed`, `Mark as read` / `Mark as unread`, accent when unread;
  - `Open in Telegram`, external icon, only if `tg_link`.
- Content: `RichText` sanitized HTML; fallback `Media message` (English) when content empty and media exists.
- Media:
  - `mediaList` uses `media_items`, then `media_list`, then `media`. All URLs built as `${VITE_API_BASE || '/api/v1'}/media/${encodeURIComponent(file_id)}`.
  - Gallery when >1 all-image items: grid (2 cols for 2 items, else 2 cols mobile / 3 cols ≥640px), square crops, each button opens lightbox at index. Label English `Enlarge image N of M`.
  - Single image: clickable button opens lightbox; uses `width/height` and inline `aspectRatio` when known, but class `max-h-[28rem] w-full object-cover` (448px cap, crops) — defect D9.
  - Video: inline `<video controls preload="metadata">` with `max-h-[28rem] w-full`; overlay enlarge button opens lightbox as video.
  - Audio/voice: inline `<audio controls preload="none">`.
  - Other/document: anchor styled as file row with name, rounded size (`sizeKb` KB) and duration; opens media URL in new tab.
  - Error fallbacks: `Media unavailable`, `Video unavailable`, `Audio unavailable` (English).
- Footer: views/forwards/replies counts when non-zero (`۴`–style? raw interpolation, English digits) and `Open in Telegram` link (English) in addition to header action.
- **Duplicate `timeAgo`** local function returns `just now`, `Nm ago`, `Nh ago`, `Nd ago`, else `toLocaleDateString()` without locale (D5).
- No channel avatar URL usage; `Channel.avatar_url` is never resolved for feed items (D6).

### 3.3 `MediaLightbox.vue`

- `v-if="open"` fixed full-screen overlay (`bg-black/90`, z-50), `role="dialog"`, `aria-modal="true"`, label `Media preview, N of M` (English).
- Supports image/video, prev/next buttons (`hasPrev`/`hasNext`), close button, counter `N / M` (Latin digits), optional caption (`item.title`, original filename).
- Keys: Esc closes, `ArrowLeft` → `prev`, `ArrowRight` → `next` (not RTL-aware; on RTL users may expect mirrored). No focus trap, no focus restore, no click-on-image close, backdrop click closes via separate overlay div.
- Loading flag exists but `loading` is never set to `true` in this file; error state `Unable to load media` shown after image/video error. Error emits to parent but parent only stores `mediaError`.

### 3.4 `ChannelsView.vue` — `/channels`

- Loads `api.channels()` + `api.categories()` in parallel; loading skeleton cards; error banner (English).
- Header English: `Channels`, description, note that public channels use public web preview and private/invite links need `Telegram Setup (private channels only)` link.
- Add form card: `username` (`Username or URL`, placeholder `@channel`), category `<select>` (`None` + categories), `description` optional, `Add channel` button (disabled while loading or empty). Calls `createChannel({ username, category_id: category_id || null, description: description || null })`, resets fields, reloads. Public web preview note: ~20 newest posts per run, no full history/history-limit.
- List per channel: title, `@username`, enabled/disabled badge, source badge (`Public web` or `Telegram (private)`), last sync status badge, category name, `last sync` localized via `new Date().toLocaleString()` (English digits/calendar unless environment locale), error paragraph `Sync error: ...` when present, and additional note for non-mtproto channels. Actions: `Sync` (POST sync, spinner, reload after 2 s; no polling), `Enable`/`Disable` (PATCH `is_enabled`), `Remove` (confirm dialog, DELETE, reload). Physical `ml-2` in template (D3).
- No UI to edit category, description, auto-sync, history limit, or title, although `api.updateChannel` accepts them. No bulk sync.
- Empty state: `No channels yet` + instruction.

### 3.5 `CategoriesView.vue` — `/categories`

- Loads `api.categories()`; skeleton cards; error banner.
- Create form: `Name` (Enter triggers create), `Slug` (falls back to lowercase name with spaces → `-`), `Description` optional; `Create` disabled unless name/loading. Calls `createCategory`, resets, reloads.
- List: name, `/slug`, `channel_count` + `channel(s)` (`channel`/`channels` English interpolation), description if present; `Delete` with confirm noting channels lose the category; reload.
- No edit UI (API supports PATCH). Empty state `No categories yet`. Header English.

### 3.6 `SyncView.vue` — `/sync`

- Loads `api.syncStatus()` and `api.syncJobs(20)` in parallel.
- Header `Synchronization` + `Reconcile all` button (POST `/sync/reconcile`, reload after 2 s). No per-channel sync here (that is in `/channels`); no polling.
- Channel cards: title, raw `last_sync_status || never`, last success time (`toLocaleString()`), source label (`Telegram`/`Public web`), `last_sync_error` inline red, status pill class by `ok` / `rate_limited` / other.
- Recent jobs list: `Job #id · mode · channel <id|all>`, status, error if any; empty text `No jobs yet.`.
- Loading is plain text `Loading…`; error is a red banner (no retry button).
- Note: the actual `/sync/jobs` list and `/sync/status` are newer than the older API spec; the client uses those endpoints.

### 3.7 `SettingsView.vue` — `/settings`

- Loads `api.settings()`; skeleton cards; error banner.
- Header `Settings`, subtitle, `Save changes` button disabled unless any draft differs from loaded and not saving. On save, sequentially PATCHes **every** setting with its draft string (or `null`), reloads.
- Per-setting card: key as label, `Input` bound to draft, helper = description when present.
- Empty state `No settings available.`.
- No grouping, type-aware controls (booleans/numbers/JSON are plain text), reset, or per-setting dirty state. Header/buttons English.

### 3.8 `TelegramSetupView.vue` — `/telegram-setup` (optional private channels)

- Loads `/telegram/status` on mount; derives step among `credentials | phone | code | password | done` from `configured`, `authorized`, `needs_phone`, `needs_code`, `needs_password`. Error initially `Failed to load status` etc.
- Progress indicator: 4 steps as bars/chevrons; `progress` computed.
- **Credentials**: shows API ID / API Hash fields only while `!configured`; validates `parseInt(apiId)` and `apiHash.length >= 10`; POST `/telegram/setup`; after configured shows status/continue.
- **Phone**: country-code phone input; requires `+` and length ≥ 7; POST `/telegram/connect/start`, moves to code step on success.
- **Code**: POST `/telegram/connect/code`; on error 400 `"Two-step verification password required."` moves to password step.
- **Password**: POST `/telegram/connect/password`; sets authorized + done.
- **Done**: green check, `Continue to Channels` → `/channels`.
- External link to `my.telegram.org/apps`; back buttons step backwards; errors shown in alert banner; loading disables buttons. All copy English. No disconnect button or status reset UI (API supports `/telegram/disconnect`).
- Security: API hash/password are not persisted client-side; never returned by status endpoint.

### 3.9 `LoginView.vue` and `SetupView.vue`

- Centered cards on dark `surface-950` regardless of theme tokens; gradient-free simple card, `T` mark, English titles.
- Login: username/password, loading button text `Signing in…`/`Sign in`, error card, redirect `/` on success. Uses proper labels + autocomplete attributes.
- Setup: username/email(optional)/password(min 8), loading `Creating…`/`Create Account`, error card, redirect `/` on success. No password strength or confirmation field.
- Both guest-only.

### 3.10 UI primitives (`components/ui/*`, `Icon.vue`)

- `Button` (variants default/outline/danger, loading spinner/disabled), `Input` (label/helper/error, `v-model`), `Card` (bordered/padding), `Badge` (info/success/warning/error/default, sizes), `Avatar` (initials circle from label, no image prop), `Dialog` (generic wrapper), `RichText` (sanitized content with link handling), `Icon` (inline SVG path map).
- Several pages bypass primitives with raw Tailwind classes and inline widths, so visual states are not fully centralized.

---

## 4. Keyboard shortcuts and focus

| Context | Keys | Behaviour |
|---|---|---|
| Global shell | `Ctrl+K` / `Cmd+K` | Toggle `CommandPalette`. Works while typing. |
| Feed (`useFeedShortcuts`) | `/` | Clicks `.search` in `TopBar`, opening palette. Only when not typing, no dialog open. |
| Feed | `j` | Move focus to next `[data-feed-card]`; if none selected starts at index 0; scrolls card to centre (`smooth`, or `auto` under reduced motion), focuses card. |
| Feed | `k` | Move focus to previous card; clamps at 0; if none selected also selects index 0. No wrap. |
| Feed | `ArrowDown` / `ArrowUp` | **Not bound** in feed (only in palette and lightbox left/right). |
| Feed, card focused | `e` | Toggle read state of the focused card. |
| Feed, card focused | `b` | Toggle bookmark of the focused card. |
| Feed, card focused | `o` | Open `tg_link` in new tab. |
| Feed, card focused | `Enter` / `Space` | Native button activation only for inner buttons; card itself has no Enter action. |
| Palette | `ArrowDown` / `ArrowUp` | Move selection over results (clamped, no wrap). |
| Palette | `Enter` | Choose selected result. |
| Palette / native dialog | `Esc` | Close. |
| Lightbox | `Esc`, `ArrowLeft`, `ArrowRight` | Close / previous / next (not mirrored for RTL). |
| Anywhere | modifiers | Feed shortcuts ignore Ctrl/Meta/Alt; palette toggle only handles Ctrl/Cmd+K. |

Suppression: shortcuts ignore events when target is inside `input, textarea, select, [contenteditable='true']` or an open `dialog`. `useFeedShortcuts` resets its index whenever feed item count changes; the focus marker is `data-focus="true"` on the article. No shortcut opens a reader (there is no reader view), no `?` help overlay, no Escape to clear filters.

---

## 5. State matrix (current implementation)

| State | Where | What exists today | Gaps |
|---|---|---|---|
| Auth boot | `App.vue` | Empty `.boot` block with `aria-busy` | No visual loader; full-page jump when resolved |
| Login / setup submitting | auth pages | Button disabled + text change | No inline field validation beyond native `required`/`minlength` |
| Feed initial loading | `FeedView` | 3 skeleton cards | Skeletons lack `aria-hidden`/status copy |
| Feed loading more | `FeedView` | 3 skeletons below list + sentinel | Observer may fire repeatedly while button shown; no end-of-feed explanation beyond text |
| Feed error | `FeedView` | Inline alert empty-state with error + retry | Only when `items` empty; fetch/load-more errors with existing items overwrite `feed.error` but template ignores it |
| Feed empty — all | `FeedView` | Heading + instructions + link to channels | English server messages surface directly |
| Feed empty — unread / bookmarks | `FeedView` | Specific heading + generic filter note + `حذف فیلترها` | No illustration or hint to browse all channels |
| Read toggle | `MessageCard` → store | API PATCH then full refetch | No optimistic update, button not disabled during request, errors invisible |
| Bookmark toggle | store | POST/DELETE then refetch, toast on click | Fire-and-forget; errors silently ignored; stale toast if fail |
| Mark all (loaded) | `DigestPanel` | Sequential side effect after PATCH then feed + digest refresh, toast | Marks only loaded page despite label looking global; button only `disabled` while marking |
| Digest loading / error | `DigestPanel` | `…` in big number; status card shows error | Entire panel hidden under 1180px, so unread count/shortcuts disappear |
| Media loading/error | `MessageCard` | Error overlays with English text | No loading skeleton/placeholder; video/audio errors replace controls inconsistently |
| Media lightbox | `MediaLightbox` | Image/video viewer, prev/next, error state | No focus trap/restore, no RTL arrow semantics, loader never shown |
| Search palette | `CommandPalette` | loading / empty / results; keyboard selection | No server pagination, no group headings, no shortcut footer, no `aria-activedescendant` |
| Channels loading/add/sync/errors | `ChannelsView` | Skeletons, form error banner, per-row spinner, sync error paragraph | Enable/remove errors overwrite global banner; no row-level pending lock; no edit |
| Categories loading/create/delete | `CategoriesView` | Skeletons, banner, empty state | No edit; no delete loading state |
| Sync loading/error/jobs | `SyncView` | Plain loading text, banner, empty job text | No retry button; channel errors not marked in list except raw text; no live updates |
| Settings loading/save | `SettingsView` | Skeletons, banner, dirty-gated save | Sequential PATCHes all fields; no success toast; partial failure leaves mixed state |
| Telegram wizard | `TelegramSetupView` | Steps + loading + errors + done | English-only; no disconnect/reset; load status error still renders credentials form |
| Theme | `index.html` inline script + `ui` store | `localStorage.tf-theme`; first visit uses `prefers-color-scheme`; toggles `[data-theme=dark]` | No explicit `system` option or live OS change listener; theme button uses `◐` and no state label; no `color-scheme` on `html` |
| Direction/language | `index.html` inline script + `ui` store | `localStorage.tf-dir` (`rtl` default, `fa`; or `ltr`, `en`) | Direction flip does not translate; strings are not i18n-driven; no per-locale number/date abstraction |
| Auth expiry / 401 | `api/client.ts` | Throws `ApiError`; pages show raw message | No global redirect to `/login` or session-refresh handling |
| 404 | router | Redirects to `/` | — |

---

## 6. API surface used by the frontend

Base: `VITE_API_BASE || "/api/v1"`; `credentials: "include"`; JSON headers. Handles `204` as `{}`; errors prefer `body.error.message`, then `body.detail`, else `Request failed: <status>`. Session is a server-side cookie; no bearer tokens.

| Method | Path (under `/api/v1`) | Used by | Important params/body |
|---|---|---|---|
| POST | `/auth/setup` | Setup | `{ username, email|null, password }` → `{ user }`; only when no user exists |
| POST | `/auth/login` | Login | `{ username, password }` → `{ user }` |
| POST | `/auth/logout` | API only (unused UI) | → `{ detail }` |
| GET | `/auth/me` | Router guard | → `User { id, username, email, role, is_active }` |
| PATCH | `/auth/me` | API only (unused UI) | `{ email?, password? }` |
| GET | `/channels` | Channels, Palette | → `Channel[]` |
| POST | `/channels` | Channels | `{ username, category_id?, description?, sync_auto?, sync_history_limit? }` → `Channel` |
| GET | `/channels/{id}` | API only | channel detail |
| PATCH | `/channels/{id}` | Channels (enable/disable) | arbitrary partial fields accepted by API |
| DELETE | `/channels/{id}` | Channels | 204 |
| POST | `/channels/{id}/sync` | Channels | triggers sync, returns sync result |
| GET | `/channels/{id}/sync-status` | API only | sync state for one channel |
| GET | `/categories` | Categories, Channels | → `Category[]` |
| POST | `/categories` | Categories | `{ name, slug?, description? }` |
| PATCH | `/categories/{id}` | API only (unused UI) | partial |
| DELETE | `/categories/{id}` | Categories | 204; channels reassigned/lose category |
| GET | `/feed` | Feed, Digest | `page`, `page_size`, `sort` (`-sent_at` default; `sent_at` for catch-up), `channel_id`, `category_id`, `is_read`, `bookmarked`, `search`; API also supports `start_date`/`end_date` |
| GET | `/search` | Palette | `q`, `page_size` (client uses 20; API supports channel/category/date/read filters + pagination) |
| PATCH | `/posts/read` | Card read, mark all loaded | `{ posts: [{ channel_id, message_id }], is_read }` → `{ updated }` |
| POST / DELETE | `/posts/bookmark` | Card bookmarks | `{ channel_id, message_id }` → `{ bookmarked }` (POST returns 201) |
| GET | `/media/{file_id}` | Card img/video/audio/doc, Lightbox | session-authenticated stream; validated content type; inline/attachment as appropriate |
| GET | `/media/{file_id}/meta` | API only | media metadata |
| POST | `/media/backfill` | API only (no UI trigger) | creates backfill jobs |
| GET | `/media/backfill/status` | `MediaRecoveryStatus` | totals/pending/processing/downloaded/failed/unavailable/retry_scheduled/retryable |
| GET | `/media/backfill/jobs?limit=` | `mediaRecovery` store | recent jobs |
| POST | `/sync/reconcile` | Sync page | trigger global reconcile |
| GET | `/sync/status` | Sync page | `{ channels: Channel[] }` |
| GET | `/sync/jobs?limit=&status=` | Sync page | `SyncJob[]` (`id, channel_id, mode, status, requested_by, error, created/started/finished_at`) |
| GET | `/settings` | Settings | `Setting[] { key, value, description, updated_at? }` |
| PATCH | `/settings/{key}` | Settings | `{ value: string|null }` |
| GET | `/telegram/status` | Telegram setup | `{ configured, authorized, needs_phone, needs_code, needs_password }` |
| POST | `/telegram/setup` | Telegram setup | `{ api_id, api_hash }` |
| POST | `/telegram/connect/start` | Telegram setup | `{ phone }` |
| POST | `/telegram/connect/code` | Telegram setup | `{ code }` |
| POST | `/telegram/connect/password` | Telegram setup | `{ password }` |
| POST | `/telegram/disconnect` | API only (unused UI) | logout MTProto session |
| GET | `/health`, `/health/ready` | infra only | liveness/readiness (`/api/health` is not a route) |

**Response and schema notes**

- Paginated list envelope: `{ items, total, page, page_size, pages }`.
- `Post`: `channel_id`, `message_id`, `grouped_id`, `sent_at`, `content` (HTML), `content_preview`, `media_type`, `media`, `media_items`, `media_list` (alias), `views`, `forwards`, `replies`, `is_read`, `is_bookmarked`, `tg_link`, `channel { id, title, username, category_name, source? }`.
- `Channel`: `id, title, username, url, category_id, category_name, description, is_enabled, sync_auto, sync_history_limit, last_sync_at, last_sync_status, last_sync_error, synced_message_id, avatar_url, source?`. **Observed quirk:** the list endpoint `GET /channels` returned `category_name: null` for assigned channels while the feed item `channel.category_name` was populated; the frontend Channels page therefore showed no category name for channels even though assignments existed. The final implementation must join or resolve category names consistently (or the mockup data must not be mistaken for API behaviour).
- `Category`: `id, name, slug, description, user_id, channel_count, created_at, updated_at`.
- `Settings` values are strings (or null) in the generic editor; types are not declared per key.
- Older `docs/API_SPECIFICATION.md` mentions `/users/me`; the actual client/backend uses `/auth/me`. It also omits `/sync/jobs`, `/media/backfill*` and `/telegram/*` details, which exist in the backend and client. No API changes were made in Phase 1.
- Media URLs need the session cookie; any redesign must keep same-origin `/api/v1/media/...` URLs and must not bypass auth.
- `sent_at` timestamps in the live fixture are stored with clock values about 11 hours ahead of the UTC wall clock, which makes fresh posts display as “just now”. This is a data/sync-time artifact, not a frontend timezone bug; mockups use fixed Persian display times instead.

---

## 7. Localization, bidi, RTL, accessibility, responsive — current gaps

- **No i18n framework.** No `vue-i18n`, no locale files/messages, no missing-key test. UI copy is hardcoded: admin pages are almost entirely English; feed shell mixes Persian and English (`Unread message.`, `Open in Telegram`, `Media message`, action labels, error toasts, time units). The `EN`/`فا` toggle flips `dir`/`lang` but leaves strings unchanged, so the Persian RTL page shows English admin screens and the English LTR page still shows Persian labels. This is the largest defect cluster (D4).
- **Dates/numbers.** `utils/format.ts` has `formatNumber` + `formatRelative` keyed only off `document.dir`; `MessageCard.vue` duplicates and bypasses it (D5). Admin pages use raw `toLocaleString()` / `toLocaleDateString()` without specified locale/calendar, so Persian users get Gregorian/English formatting from the browser default. No Jalali calendar formatting, no Persian digit normalization in admin pages, no bidi isolation around mixed Latin usernames, URLs, or numbers.
- **Physical CSS / RTL.** `ml-2` in Channels/Sync/Categories; `left/right` in Lightbox overlay arrows (`ArrowLeft` maps to `prev` even in RTL); fixed sidebar border and drawer transforms in `tf.css` use `[dir=rtl]` patches in places; `AppRail`/`TopBar`/`DigestPanel` order assumes LTR in docs but grid visually reorders in RTL; `App.vue`/`styles.css` use `start/end` in many utilities but not consistently; physical `translateY` in toast is harmless. `RichText`/links do not isolate LTR runs. No `unicode-bidi: isolate`/`bdi` strategy.
- **Accessibility.** Focus outline only `:focus-visible` with 10px radius; `MessageCard` article is tabbable (`tabindex=0`) without an action; lightbox lacks focus trap/restore and `aria-modal` handling beyond attribute; palettes use `role=listbox` rows as `<li>` without option IDs/`aria-activedescendant`; toasts lack `role=status`/live region in host; icon button labels are partly English under Persian UI; status colors are not the only cue everywhere but contrast is unverified; skeleton containers lack `aria-busy` in most admin pages; target sizes in desktop rails/topbar are 32–48px with some 28–36px controls below 44px on touch.
- **Responsive.** Breakpoints are fragmented: `tf.css` rail hides at 720px while `styles.css`/Tailwind uses `sm 640 / md 768 / lg 1024 / xl 1280`; `DigestPanel` hides at 1180px without replacement. On phones admin pages have usable single columns but no bottom nav for `/categories` or `/sync` (only feed/bookmarks/channels/settings in `MobileTabBar`); mobile feed filters are only in the page bar while search is in TopBar; no persistent reader.
- **Themes/tokens.** Tokens are declared in three places with conflicting values: `src/styles.css` (`--bg:#EEF1F6`, `--accent:#3D5AFE`, dark accent `#7B90FF`, rounded `0.75rem` cards), `src/styles/tf.css` (same light defaults, overrides shell, dark `--accent:#7B90FF`, pill radii, custom shadows), and `tailwind.config.js` (`accent.light:#6658D9`, `accent.dark:#7B90FF`, darkMode selector vs config). `styles.css` even contains a commented-out dark token line. There is no `tf` Vue plugin, Reka UI, or ConfigProvider. Only 5 Vazirmatn weights are @font-face declared in `styles.css` while 9 exist in `public/fonts/webfonts/`; `index.html` additionally loads Vazirmatn from Google Fonts (cross-origin/CSP risk, duplicates self-hosted font).
- **Motion/scrolling.** `styles.css` sets `--tf-duration-*` to `0.01ms` under reduced motion; `tf.css` removes all transitions under reduced motion; `MediaLightbox` has an opacity transition with no reduced-motion override for `.animate`; cards use `scrollIntoView({ behavior: smooth })` unless reduced motion is requested (good). `100vh` is used for rail/panel/digest heights with no `100dvh` fallback on mobile.

---

## 8. The ten defects — code map and reproduction

| # | Defect | Code / where | Observed effect | Required in redesign |
|---|---|---|---|---|
| D1 | Unread badge appears on every rail item | `components/shell/AppRail.vue:34` (`v-if="unread > 0"` inside `v-for`), items lines 12–17 | `#navUn` count is attached to all 6 rail links, not only feed/unread | Count belongs to the feed/unread entry only (or explicit per-view counts); no duplicated same number on unrelated destinations |
| D2 | Query-insensitive active navigation | `AppRail.vue:25-28` (`active-class="on"`, no exact), `MobileTabBar.vue:15-19` | On `/?filter=bm`, both `خوراک` (`/`) and `نشان‌شده‌ها` (`/?filter=bm`) are active; channels route can keep feed highlighted; mobile same | Active state derived from full route including query filter, not just path prefix |
| D3 | RTL layout and CSS breakage | physical `ml-2` (`SyncView.vue:57`, `ChannelsView.vue`, `DigestPanel.vue`), Lightbox fixed left/right nav and arrow semantics (`MediaLightbox.vue:53-56`, 80-108), shim `[dir=rtl]` hacks in `styles/tf.css:52`, mixed `start/end` priorities | Spacing lands on wrong side in RTL; arrows/prev-next semantics don't mirror; source order reads incorrectly in places | Logical properties everywhere (`margin-inline-*`, `padding-inline-*`, `inset-inline-*`), mirrored drawer/reader transitions, RTL-correct arrows, no RTL patch overrides |
| D4 | No real localization; mixed hardcoded English/Persian | All pages/components; `TopBar.vue` `EN/فا`; `MessageCard.vue` labels and fallback text; `DigestPanel.vue` error toasts; admin page headers/actions | `fa-rtl` screenshots still contain English headings, buttons, errors; switching direction does not change language | Vue 3 + `vue-i18n` with `fa`/`en` catalogs, missing-key test, locale-aware direction, all strings translated, `Intl` Persian digits/Jalali, bidi isolation |
| D5 | Duplicate English `timeAgo` in message card | `MessageCard.vue:74-89`; compare `utils/format.ts:9-20` (`formatRelative`) | Card shows `just now` / `5m ago` despite Persian UI and ignores locale/calendar; two divergent implementations | Single formatter using `Intl.RelativeTimeFormat`/`DateTimeFormat` per locale; no duplicate logic |
| D6 | Avatar image never rendered from channel data | `MessageCard.vue:154` uses `<Avatar :label>` initials only; `MessageCard` has no avatar URL lookup; `/feed` channel payload has no `avatar_url` | Real channel avatars stored via `Channel.avatar_url` are not shown; all cards show initials circles | Resolve channel avatar URL for feed items (API or store mapping) and render with accessible fallback, keeping same-origin media rules |
| D7 | `Linuxor ?` looks like broken text | Live channel title; `docs` / API data; mockups `assets/posts.js` title | Source channel title literally contains `?`, appears as `Linuxor ?` in LTR/RTL mixes; not an encoding defect and not introduced by the frontend | Keep source title intact (do not rewrite DB), isolate mixed-direction runs (`dir="auto"`/`bdi`) so it renders cleanly; document provenance |
| D8 | No bidi isolation around mixed content | `MessageCard.vue` header/time, titles, `RichText` links, `DigestPanel` channel names, mockup data where fixed | Latin usernames, URLs, digits and Persian punctuation visually collide or reorder; `?`/parentheses jump | `dir="auto"`/`bdi`/`unicode-bidi: isolate` around mixed titles, handles, time/date, numbers and links; test RTL and LTR |
| D9 | Oversized/clipped media, no reserved layout | `MessageCard.vue:272` image `max-h-[28rem] w-full object-cover`, `:296` video `max-h-[28rem]`; `styles/tf.css:65` `.media{height:210px}` placeholder | Single images are cropped/capped at 448px and can dominate the card; galleries square-crop everything; media jumps layout when media loads | Bounded media inside cards/reader (thumbnails in lists, `max-height` + `object-fit: contain` for tall/portrait, ratio boxes/aspect-ratio, width/height) with no essential content lost |
| D10 | Permanent digest clutter + duplicated conflicting tokens | `App.vue` always renders `DigestPanel`; `DigestPanel.vue` big number/ETA/bars/shortcuts/mark-all/`MediaRecoveryStatus`; `styles.css`, `styles/tf.css`, `tailwind.config.js` duplicate tokens; `index.html` Google Fonts + only 4/9 weights declared | Large-number widget and six cards consume the right rail permanently even when not useful; two accent palettes and radii/shadows conflict; cross-origin font request; generated-looking glass/blur/pills | One semantic token source of truth (light/dark/system, no flash), no permanent filler; contextual compact status/actions, remove non-product widgets, self-hosted fonts only, calm reading surfaces |

**Additional observed issues to resolve during implementation (not in the original ten):**
- No reader/detail view; reading a long post means scanning a card or leaving for Telegram.
- No logout/profile UI despite store support; no edit flows for channels/categories/settings validation.
- No system-theme option; no live `prefers-color-scheme` change handling.
- `RichText` sanitizer and CSP must remain intact; no weakening of HTML sanitization.
- `Document` media link for non-media files is fine, but `mediaError` is shared across multiple card instances' refs? Each card has own ref — okay; lightbox has no body scroll lock.
- The `/channels` list `category_name: null` quirk (see §6) makes category assignment invisible in admin UI.
- Activity toasts still English; stat counts use raw Latin digits.

---

## 9. What the redesign must keep (contract checklist)

- **Routes and guards:** `/`, `/login`, `/setup`, `/telegram-setup`, `/channels`, `/categories`, `/sync`, `/settings`, catch-all → `/`; guest-only login/setup; auth-required others; shareable `/?channel=&filter=unread|bm`.
- **Auth/session:** cookie-based; first-admin setup; login error surfaces; no credential storage.
- **Feed data:** paginated server feed with infinite scroll and load-more; filters all/unread/bookmarks; search palette across channels and posts; digest unread count derived from API; mark read/unread; bookmark/unbookmark; open Telegram link; media playback/lightbox incl. gallery, video, audio, documents, error fallbacks; read/unread and bookmark states persisted through API.
- **Channel management:** add public channel (username/URL) with optional category/description; sync; enable/disable; remove with confirmation; view sync state/error/avatar; note public web vs MTProto.
- **Categories:** create (name/slug/description), list with counts, delete with confirmation.
- **Sync:** overview per channel, recent jobs, reconcile all.
- **Settings:** load and save key/value settings (preserving generic keys / helper text).
- **Telegram setup:** optional credentials → phone → code → password → done wizard with status recovery and validation.
- **Keyboard:** `/`, `Ctrl/Cmd+K`, `j`/`k` (or documented equivalent) card navigation, `e` read, `b` bookmark, `o` open Telegram, palette arrows/Enter/Esc, lightbox Esc/arrows; ignored while typing or in dialogs.
- **State handling:** loading, error, empty, saving states for every async surface; reduced-motion support; focus-visible; same-origin fonts/assets/CSP constraints; 360px–wide support; both themes and both directions/locales.
- **No invented features:** a redesign may reorganize (e.g. channels as board columns, compact digest) but must not drop existing capabilities or add fake behaviours.

---

## 10. Data provenance and caveats

- **Environment:** local `docker compose up -d` (`db`, `tgfeed`, `api`, `worker`); API on `http://localhost:8000` (`/api/v1`), Vite dev server on `http://127.0.0.1:5173`.
- **Database:** a **fresh Compose stack** was initialized for Phase 1; no pre-existing TelegramFeed DB volume existed. No volumes were deleted or reset. Categories and channel assignments are synthetic seed data created through the real API; channels, posts, media, and avatars came from real public Telegram sources synced by the running tgfeed worker.
- **Seeded content used in screenshots and mockups:**
  - Admin user created through the real setup flow (credentials are not written into the repository).
  - Categories: `فناوری` (tech, id 1), `خواندنی‌ها` (reading, id 2), `روزمره` (daily, id 3).
  - Channels: `Linuxor ?` (`linuxor`, id 1), `Digiato | دیجیاتو` (`digiato`, id 3), `ورزش سه` (`varzesh3`, id 4). Also present in the DB but not used in the 17-post mockup selection: `tasnimnews` (id 5, sync error/no posts), `sakhtafzarmag` (id 6, synced), `jadi` (id 7, sync error); channel 2 was deleted during fixture setup.
  - Assignments: 1/3/6 → category 1, 7 → category 2, 4 → category 3, 5 → none.
  - Feed at capture time: **62 posts**; the three selected channels supplied real sync data (1/3/4). Demo avatars for those three channels are saved from Telegram. Real stored avatars/media were verified through the API.
- **Mockup subset:** `design/directions/assets/posts.js` contains **17 real posts** selected from the 62 synced posts (6 Linuxor, 6 Digiato, 5 Varzesh3). Titles, deks and body blocks are lightly formatted from stored Telegram HTML (markup removed, wording preserved; one leading body paragraph identical to the title was later de-duplicated in rendering only). Unread/bookmark flags are explicit **mockup state**, not DB state. Times are fixed Persian display strings (`امروز`/`دیروز` + Persian clock) rather than live relative times; the real feed's stored `sent_at` artifacts are noted in §6.
- **`Linuxor ?`:** the literal question mark is part of the real channel title returned by live `t.me/s/linuxor` HTML and tgfeed RSS, not a frontend encoding bug and not a reason to alter stored data. Mockups keep the title and apply `dir="auto"`/bidi isolation.
- **Before screenshots:** `design/before/` has **96 full-page viewport captures** = 8 screens (`feed`, `channels`, `categories`, `sync`, `settings`, `telegram-setup`, `login`, `setup`) × 2 directions/locales (`fa-rtl`, `en-ltr`) × 2 themes × 3 widths (`1440`, `768`, `390`), plus **13 state captures** (`states/`): unread filter, channel linuxor, bookmarks empty, palette results/empty across fa/en and light/dark, lightbox. `report.json` recorded 0 horizontal-scroll failures. The before images are from the seeded fresh-stack data, not a customer database.
- **How directions differ from live app:** the three HTML directions are standalone static mockups using self-hosted fonts and local real assets under `design/directions/assets/`; they do not call the backend and do not modify any file under `frontend/src/` or `backend/`. All three implement the same core interactions as demo scripts (theme, view/category filters, bookmark/read toggles, search palette, reader, shortcuts, empty states, toasts) on the shared 17-post subset.

---

## 11. Phase 1 artifacts

| Path | Contents |
|---|---|
| `design/before/` | 96 before screenshots + `states/` 13 state captures + `report.json` |
| `design/directions/a-reading-room.{html,css,js}` | Direction A — «اتاق مطالعه» / calm Persian reading room |
| `design/directions/b-front-page.{html,css,js}` | Direction B — «صفحهٔ اول» / editorial front page |
| `design/directions/c-channel-board.{html,css,js}` | Direction C — «تختهٔ کانال‌ها» / channel-column board |
| `design/directions/assets/` | shared real posts (`posts.js`), local media/avatars, self-hosted OFL fonts + `fonts.css`, favicon |
| `design/directions/shots/` | 24 final previews: each direction at 1440 light/dark, 768 light, 390 light/dark, reader at 1440/390, search at 1440 |
| `design/INVENTORY.md` | this inventory |
| `design/README.md` | Phase 1 summary, how to view, direction comparison, recommendation, verification |
| `frontend/scripts/before-screenshots.mjs` | Playwright before-capture harness (no app source changes) |
| `frontend/scripts/verify-design-directions.mjs` | Playwright interaction and width-sweep harness for the three directions (259 checks) |

No commits have been made. The working tree contains only untracked Phase 1 artifacts under `design/` and the two helper scripts under `frontend/scripts/`; application source, backend, database, and Docker volumes are untouched.
