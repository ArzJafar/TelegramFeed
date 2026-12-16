# TelegramFeed — UI/UX Specification

## 1. Visual Direction

Modern, dark, elegant, minimal, editorial, and professional. Inspired by the product experience of Feedly and Inoreader (reference only — no assets or designs copied).

- Dark mode is the primary theme; light theme is a future enhancement.
- Clean typography, generous whitespace, subtle borders, refined shadows.
- Message cards feel like editorial items, not admin rows.

## 2. Fonts

- Primary: **Vazirmatn** (SIL Open Font License) — supports Persian and Latin; excellent for RTL/LTR.
- Fallback: system sans-serif stack.

## 3. Layout

### Desktop
- **Left sidebar** (collapsible): navigation + categories.
- **Top bar**: app title, global search, user menu, theme toggle.
- **Main column**: unified news feed with filters (channel, category, date, read/unread), sorting, and message cards.
- **Right optional panel**: message detail / reading view (can be inline or overlay).

### Mobile
- Sidebar becomes a drawer/overlay.
- Feed is single-column.
- Filters accessible via a bottom or top sheet.

## 4. Navigation

- All Feeds
- Unread
- Bookmarks
- Categories
- Manage Channels
- Settings

## 5. Message Card

Each card shows:
- Channel avatar (fallback: initials badge).
- Channel name.
- Category label (badge).
- Publication time (relative + absolute).
- Message content (sanitized, readable).
- Media preview (photo/video) when present.
- Read-state indicator (dot / background).
- Bookmark action (star).
- Original Telegram link ("Open in Telegram").

## 6. Themes & Direction

- **Dark theme** (primary): dark surfaces, muted text, accent color for actions and unread indicators.
- **English LTR** and **Persian RTL** are first-class, handled at the design-system level:
  - `dir` attribute on `<html>`; logical CSS properties (`margin-inline-start`, `padding-inline-end`, etc.).
  - Sidebar mirrors in RTL; icons flip where semantically appropriate.
  - Numbers/dates remain LTR inside RTL text (Unicode bidi handled).
- No isolated RTL CSS fixes; direction is baked into components.

## 7. States

- **Loading:** skeleton cards, spinner on actions.
- **Error:** inline error messages, retry actions, graceful degradation.
- **Empty:** illustrated empty states for "no channels", "no unread", "no bookmarks", "no search results" with clear next actions.
- **Sync status:** channel sync state badge (syncing, ok, error, rate-limited) with last sync time.

## 8. Key User Flows

1. **Onboarding:** setup admin → log in → add Telegram channel → trigger sync → see posts in feed.
2. **Reading:** open feed → filter unread → read a post → mark read → bookmark → open original on Telegram.
3. **Managing:** Settings → Manage Channels → add/remove channel, assign category, toggle sync, view sync errors.
4. **Searching:** global search → type query (incl. Persian) → see ranked results → filter by channel/category/date/read state.
5. **Embedding:** enterprise admin sets `TRUSTED_EMBED_ORIGINS` → embeds TelegramFeed in iframe → users log in and read.

## 9. Responsiveness

- Breakpoints: mobile (< 768px), tablet (768–1024px), desktop (> 1024px).
- Feed cards stack vertically on mobile; multi-column only on desktop where appropriate.
- Touch-friendly tap targets (≥ 44px).

## 10. Accessibility

- WCAG AA contrast on dark theme.
- Focus-visible outlines; keyboard-navigable.
- ARIA labels on icon buttons (bookmark, read toggle).
- `lang` and `dir` attributes set correctly per language.
- Reduced motion respected.

## 11. Design Tokens (suggested)

- Colors: slate/zinc dark surface, primary accent (indigo/emerald), success/warning/error semantic colors, text primary/secondary/muted.
- Spacing: 4px grid.
- Radius: 8–12px cards, full pill for badges/avatar fallbacks.
- Shadows: subtle, one elevation level for cards.

## 12. What Is NOT in MVP

- Light theme (dark only).
- Custom themes / user-chosen colors.
- Animations beyond simple transitions.
- Onboarding tutorials/wizards.
