# Phase 1: UI/UX Redesign — Implementation Plan

*This plan corrects the previous phase ordering. Phase 1 focuses on the UI/UX redesign first, per the approved roadmap. Multi-user support comes later (Phase 4).*

## 1. Design System Foundation

### 1.1 Color Token System
Implement CSS design tokens using Tailwind config + CSS variables.

**DARK THEME (`[data-theme=dark]`):**
- Background: `#0E1325`
- Sidebar: `#161C33`
- Surface: `#1C2340`
- Elevated surface: `#172338`
- Border: `#263650`
- Primary text: `#E8EBF8`
- Secondary text: `#8B94B3`
- Muted text: `#718096`
- Primary accent: `#7B90FF`
- Primary hover: `#9A8CFF`
- Success: `#3FD3A9`
- Warning: `#FFBE3D`
- Danger: `#F87171`

**LIGHT THEME (`[data-theme=light]`):**
- Background: `#F5F7FB`
- Sidebar: `#EEF1F7`
- Surface: `#FFFFFF`
- Elevated surface: `#FFFFFF`
- Border: `#DCE2ED`
- Primary text: `#182235`
- Secondary text: `#64748B`
- Muted text: `#8995A8`
- Primary accent: `#6658D9`
- Primary hover: `#5547C7`
- Success: `#059669`
- Warning: `#D97706`
- Danger: `#DC2626`

### 1.2 Implementation
- Add CSS variables to `src/index.html` or a global stylesheet
- Extend Tailwind config `theme.extend.colors` with these tokens
- Use `css-var` approach: `color: var(--color-primary)` in Tailwind utilities
- Implement `system` theme detection via `prefers-color-scheme`
- Persist theme preference per user (API setting + localStorage)
- Prevent theme flashing on initial page load (server-rendered `data-theme` attribute)

### 1.3 Typography
- **English**: Inter, system fallbacks, weights 400/500/600/800
  - Page title: 22–26px
  - Section title: 17–20px
  - Card title: 14–16px
  - Body: 14–15px
  - Metadata: 12–13px
  - Line height: 1.5 for Latin, 1.9 for Persian
- **Persian**: Vazirmatn, weights 400/500/600/800
  - Body: 15px/1.9 line height
  - Load font efficiently: `font-display: swap`, preconnect, or self-host
  - Use `unicode-range` for subset loading

### 1.4 Language & Localization
- English default for fresh installation
- Persian fully available from application settings
- Proper localization architecture (not scattered conditionals)
- Persian requirements:
  - Full RTL support
  - Vazirmatn font
  - Correct alignment (`direction: rtl`, `text-align: right`)
  - Correct navigation direction (tab order, drawer slide)
  - Correct icon positioning (mirrored for RTL)
  - Persian date formatting (if applicable)
  - Responsive behavior
  - Proper text overflow handling (ellipsis, clamping)
- Language preference persists per user
- Support adding additional languages in the future

## 2. Application Layout

### 2.1 Desktop Layout (space permits)
Three-area architecture:

| Area | Width | Description |
|------|-------|-------------|
| **LEFT SIDEBAR** | ~240px, collapsible | Logo, feeds, unread, bookmarks, saved searches, categories, channels, sync status, settings, user profile |
| **MAIN HEADER** | Auto | Page title, global search, keyboard shortcut indicator, quick actions, language selector, theme control, user menu |
| **FEED AREA** | Max 680–760px | Primary reading column — NOT stretched across 1300px |
| **OPTIONAL READING/DETAIL PANEL** | ~400–480px (hidden < 1180px) | Collapsible panel for reading detail view |

### 2.2 Tablet Layout
Two-pane with collapsible navigation.

### 2.3 Mobile Layout
Single-pane experience with navigation drawer and dedicated post-reading view.

### 2.4 Key Layout Constraints
- No horizontal scrolling
- Media scales correctly (max-width: 100%)
- Buttons remain accessible
- Text does not overflow
- Touch targets meet 40px minimum
- Persian RTL works correctly
- Dialogs and menus fit viewport

## 3. Feed Card Redesign

### 3.1 Card Structure
Each post card follows the mockup specification:

| Element | Description |
|---------|-------------|
| **Unread state** | Accent bar on inline-start edge + stronger title opacity |
| **Read state** | Fades to 62% opacity |
| **Avatar** | Channel avatar, 40px height, logical positioning |
| **Channel info** | Title, username, timestamp |
| **Text content** | Clamped to 6 lines + "continue" link; `pre-line`, `line-clamp: 6` |
| **Media preview** | Photo/video/album aware; aspect-ratio-preserving |
| **Footer stats** | Views, forwards, replies, Telegram link, bookmark, read toggle |
| **Actions** | Appear on hover/focus; not visible by default |

### 3.2 Text Clamping
- Use ` -webkit-line-clamp: 6; -webkit-box-orient: vertical; overflow: hidden; display: -webkit-box;`
- "Continue" button/link when text exceeds 6 lines
- Long messages should not make the entire feed unpleasant to browse

### 3.3 Media Support
- **Photos**: Aspect-ratio-preserving container, click-to-expand lightbox
- **Videos**: Thumbnail preview, play/pause, duration, responsive sizing, no autoplay
- **Albums**: Group related media, sensible grid, preserve Telegram ordering
- **Audio/Voice**: Distinct icons, duration display

### 3.4 Card Behaviors
- Hover/focus states with subtle transitions
- Read/unread visual distinction (accent bar + opacity)
- Expand/collapse for long messages
- Media preview on hover
- Keyboard focus state

## 4. Interaction Quality

### 4.1 Consistent States
- **Hover**: Background color change, subtle lift/transition
- **Focus**: Visible focus ring (2px `var(--accent)`, `outline-offset: 2px`, `border-radius: 10px`)
- **Active**: Pressed state with scale/opacity adjustment
- **Disabled**: Reduced opacity, pointer-events-none

### 4.2 Keyboard Shortcuts
- `/` — focus search (when not in input/dialog)
- `j` / `k` — navigate up/down between posts
- `e` — toggle read state
- `b` — bookmark/unbookmark
- `o` — open in Telegram
- `Esc` — close panels and dialogs
- `Ctrl`/`Cmd`+`K` — command palette/search

### 4.3 Discoverable Shortcuts
- Add a keyboard shortcut help screen/overlay
- Show shortcuts in sidebar footer or settings
- Toolbar keyboard indicator in header

### 4.4 Tooltips
- Useful tooltips on interactive elements
- Hidden on focus only (not on hover) for accessibility
- Proper ARIA labeling

### 4.5 Confirmation for Destructive Actions
- Confirm dialog for: channel removal, post unbookmark, settings reset
- "Are you sure you want to remove this channel?" type messages
- Accessible modal with Escape to cancel

### 4.6 Toast Notifications
- Non-blocking messages at screen bottom
- Auto-dismiss after 3-4 seconds
- Types: success, error, info
- Example: "Channel added", "Post bookmarked", "Sync complete"

### 4.7 Loading Skeletons
- Pulse animation placeholders during data fetch
- Match the shape of the content they represent
- Display immediately on component mount

### 4.8 Empty States
- Illustrative + text explanation
- Call-to-action (e.g., "Add a channel to see messages")
- Persistent until data arrives

### 4.9 Error States
- Clear error message
- Recovery action when possible (e.g., "Retry sync", "Add channel anyway")
- Do not leave users in silent failure

## 5. Light and Dark Themes

### 5.1 Both Themes Fully Designed
- All components support both themes
- No "inverted dark theme" (use dedicated light color palette)
- Consistent across: inputs, dialogs, dropdowns, tooltips, tables, media players, empty states, skeletons, error states

### 5.2 Theme Switching
- UI control in settings page
- System preference respect (`prefers-color-scheme`)
- Persist preference per user (API + localStorage)
- Prevent theme flashing on initial load (server-rendered `data-theme`)

### 5.3 Theme Implementation
- `data-theme` attribute on `<html>`: `light`, `dark`, `system`
- CSS variables switch based on theme
- Tailwind `dark:` variant where appropriate
- Manual override takes priority over system preference

## 6. Responsive Behavior

### 6.1 Breakpoints
- **Desktop**: 1180px+ — three-pane layout (sidebar | feed | digest panel)
- **Tablet**: 720–1179px — two-pane (sidebar collapsed or hidden, feed full-width, digest panel below or hidden)
- **Mobile**: < 720px — single-pane with bottom tab bar, collapsible sidebar, drawer navigation

### 6.2 Media Scaling
- `max-width: 100%; height: auto;` for all media
- `height: 210px` with `object-cover` for post media (from mockup)
- Responsive thumbnail sizes

### 6.3 Navigation
- Desktop: visible sidebar, top navigation
- Tablet: collapsed sidebar (toggle button), persistent top bar
- Mobile: bottom tab bar, hamburger menu, drawer slide

### 6.4 No Horizontal Scrolling
- `overflow-x: hidden` on body
- Inner content respects `max-width`
- Sidebar collapses on small screens

### 6.5 Persian RTL
- `dir="rtl"` on html/body for Persian language
- Logical CSS properties (margin-inline-start, inset-inline-start)
- Mirrored icon positioning
- Correct tab order
- Persian date/number formatting

## 7. Digest Panel

### 7.1 Content
- **Unread count**: Number of unread posts (persian formatting: `fa()`)
- **Estimated reading time**: "~X minutes to catch up" based on unread count × avg read time
- **"Start catching up" button**: Jumps to oldest unread post, focus mode

### 7.2 Channel Activity Bars
- Per-channel activity bars showing recent activity
- Colored by channel (using theme accent colors)
- Hover/focus reveals channel name and post count

### 7.3 Behavior
- Sticky at top of feed area (position: sticky, top: 78px from mockup)
- Hidden when no unread posts + digest panel empty
- Click "Start catching up" focuses on oldest unread post and scrolls into view

## 8. Language and Localization

### 8.1 Localization Architecture
- Proper i18n system (not scattered conditionals)
- JSON message bundles per language
- Default English for fresh installation
- Persian available from settings

### 8.2 Persian Requirements (full)
- Full RTL layout and text direction
- Vazirmatn font loading and usage
- Correct alignment (`direction: rtl`, `text-align: right`, `float: right`)
- Correct navigation direction (right-to-left tab order, drawer slides right-to-left)
- Icon positioning mirrored for RTL (e.g., search input on right, arrows reversed)
- Persian date formatting (if applicable to the product)
- Responsive behavior at all breakpoints
- Proper text overflow handling (ellipsis `...`, clamping)
- Language preference persists per user (API setting + localStorage)
- Support adding additional languages in the future

### 8.3 Language Switching
- UI control in header/settings
- Persist per user
- System language preference fallback

## 9. Feed Card Component Updates

### 9.1 MessageCard.vue Changes
Following the mockup design:

| Change | Description |
|--------|-------------|
| **Unread accent bar** | `<div v-if="!post.is_read" class="absolute inset-y-0 start-0 w-1 bg-accent">` (start-0 for LTR, end-0 for RTL) |
| **Read opacity** | `:class="{ 'opacity-62': post.is_read }"` or Tailwind `group-hover:opacity-100` |
| **Media preview** | Enhanced: photo with lightbox, video with play button, album grid |
| **Hover actions** | `.acts` div hidden by default, `opacity: 1` on `:hover` and `:focus-within` |
| **Text clamping** | `line-clamp-6` with "continue" link when exceeded |
| **Footer** | Restyled: stats on left, Telegram link on right with `text-accent` |
| **Bookmark button** | Updated icon/label, `data-a="bm"` handler |
| **Read toggle** | Updated icon/label, `data-a="rd"` handler |
| **Telegram link** | Open in new tab with proper rel attributes |

### 9.2 CSS Changes
- Replace hardcoded colors with CSS custom properties (`var(--accent)`, `var(--surface)`, etc.)
- Add `dark:` Tailwind variant classes where appropriate
- Implement logical properties: `start-0` / `end-0` for RTL mirroring
- Add focus ring styles: `focus-visible:ring-2 focus-visible:ring-accent`
- Add `transition-colors duration-150` to interactive elements
- Add `group` hover/focus styles for nested elements

### 9.3 New Components (if needed)
- `Lightbox.vue` — image click-to-expand viewer with prev/next for albums
- `ChannelActivityBar.vue` — the digest panel channel activity bars
- `ThemeToggle.vue` — UI control for switching themes
- `KeyboardShortcuts.vue` — help overlay
- `Skeleton.vue` — reusable loading skeleton component

## 10. Backend API Considerations

### 10.1 No Breaking Changes
- Feed API (`/api/v1/feed`) returns same schema — only frontend rendering changes
- Search API (`/api/v1/search`) unchanged
- Media endpoint (`/api/v1/media/{file_id}`) unchanged
- Channel/category endpoints unchanged

### 10.2 Potential API Enhancements (Phase 2+)
- Digest panel data: unread count per user (new endpoint or existing settings)
- Reading progress tracking (optional, not Phase 1)
- Per-channel read state (already exists in reading_states table)

### 10.3 No Backend Changes Required for Phase 1
- All data structures remain the same
- Only frontend rendering and styling change
- API contracts unchanged

## 11. Files Affected

### 11.1 Vue Components (rewrite/refactor)
| File | Change Type |
|------|-------------|
| `FeedView.vue` | Layout redesign, new filter UI, digest panel integration |
| `MessageCard.vue` | Complete redesign per mockup: accent bar, media, actions, clamping |
| `ChannelsView.vue` | Updated styling, responsive adjustments |
| `CategoriesView.vue` | Updated styling |
| `TopBar.vue` | Theme control, search redesign, keyboard shortcuts |
| `Sidebar.vue` | Visual update, theme control, RTL support |
| `Button.vue` | Extended variants, focus states, logical properties |
| `Avatar.vue` | Theme-aware, larger size options |
| `Badge.vue` | Theme-aware variants |
| `Icon.vue` | Added RTL-aware path mirroring |
| `RichText.vue` | Persian RTL support, enhanced link handling |
| `RichText.vue` not found at that path → at `src/components/ui/RichText.vue` |

### 11.2 Store Updates
| Store | Change |
|-------|--------|
| `feed.ts` | Add digest panel state, unread count, reading time |
| `auth.ts` | Theme preference persistence |

### 11.3 API (no changes needed)
- All existing endpoints unchanged
- No new endpoints required for Phase 1

### 11.4 Tailwind Config
- `tailwind.config.js` — extend colors, add dark mode theme

### 11.5 Global Styles
- `src/index.html` — add `data-theme` attribute, font preconnect
- Global CSS file or `styles.css` — CSS variables for design tokens

## 12. Implementation Priority

### 12.1 MVP (Must Have for Phase 1 Completion)
1. Color token system (dark + light themes)
2. Vazirmatn font loading for Persian
3. Feed card redesign (unread accent, read opacity, text clamping)
4. Responsive layout (desktop → mobile)
5. Theme switching from UI
6. Focus visible rings on all interactive elements
7. Keyboard shortcuts basic setup (/ search, j/k navigation)
8. Digest panel with unread count

### 12.2 Nice to Have (if time permits)
1. Channel activity bars in digest panel
2. Full keyboard shortcut system (j/k/e/b/o)
3. Lightbox for media images
4. Keyboard shortcuts help screen
5. Enhanced empty states
6. Animated theme transition
7. Reduced-motion media query

### 12.8 Out of Phase 1 Scope
1. Multi-user RBAC (Phase 4)
2. Media pipeline fix (Phase 2)
3. Media cache management (Phase 3)
4. Advanced settings (Phase 5)
5. Update system (Phase 6)
6. Product features (Phase 7)
7. Production readiness (Phase 8)

## 13. Risks and Dependencies

### 13.1 Risks
- **Design drift**: Mockup improvements must not deviate from product vision
- **RTL bugs**: Persian layout may have edge cases with logical properties
- **Theme flicker**: Server-rendered theme must match client preference
- **Performance**: Excessive CSS variables or re-renders
- **Accessibility**: Focus management may introduce new issues

### 13.2 Dependencies
- **Tailwind CSS 3.4** — design tokens via `theme.extend.colors`
- **Vazirmatn font** — self-hosted or Google Fonts with `unicode-range`
- **Vue 3** — component model, composition API
- **CSS `prefers-color-scheme`** — system theme detection
- **Vue Router** — page navigation for different layouts

### 13.3 Compatibility
- Existing backend API completely unchanged
- Database schema no modifications
- No migration required
- Existing tests continue to pass
- Forward-compatible with Phase 2-8 additions

## 14. Acceptance Criteria (Phase 1)

- [ ] Dark theme fully designed and working
- [ ] Light theme fully designed and working
- [ ] System theme respect (`prefers-color-scheme`)
- [ ] English default, Persian RTL fully functional
- [ ] Responsive: desktop (3-pane), tablet (2-pane), mobile (1-pane)
- [ ] Feed cards: unread accent bar, read 62% opacity, text clamping at 6 lines
- [ ] Media preview: photos with lightbox, videos with thumbnail/controls
- [ ] Keyboard shortcuts: / focus search, j/k navigate, e read, b bookmark, o Telegram
- [ ] Digest panel: unread count, estimated reading time, "Start catching up"
- [ ] Focus visible rings on all interactive elements (2px accent, offset 2px)
- [ ] Touch targets minimum 40px
- [ ] No horizontal scrolling at any breakpoint
- [ ] Theme preference persists per user (API + localStorage)
- [ ] Frontend lint passes
- [ ] Frontend typecheck passes
- [ ] Production build passes
- [ ] Existing tests still pass (no regressions)
- [ ] No placeholder or decorative controls pretending to work

## 15. Completion Report Format

When Phase 1 is complete, report:
- Phase number and name: Phase 1: UI/UX Redesign
- Tasks completed: (list)
- Important implementation decisions: (list)
- Files changed: (list with paths)
- Tests executed: (count, results)
- GreenCI results: (if applicable)
- Documentation updated: (list)
- Known limitations: (list)
- Commit hash: (the Phase 1 commit)
- Remaining work: (Phase 2 onwards)