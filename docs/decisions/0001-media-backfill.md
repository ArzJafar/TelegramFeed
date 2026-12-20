# ADR-0001: Media backfill and pipeline repair strategy

- **Status:** Proposed (Phase 2)
- **Date:** 2026-12-20

## Context

Phase 0 verified a concrete media defect: the `media` table is empty (0 rows), no post has
`posts.media_file_id` set (0 of 439), yet 348 posts carry a `media_type` (`photo`/`video`/etc.),
and `/data/media` contains no files. Channels report a recent successful sync. The sync code
(`app/telegram/sync.py`) creates/updates a `Media` row and sets `post.media_file_id` when a
normalized message has `media.file_id`, and downloads on insert. The defect is therefore in the
persistence/backfill of historical rows, not only in DTO/URL/rendering.

## Options considered

1. Full re-sync of all channels from message 0, relying on the existing insert path to create
   `Media` rows and links.
2. Additive backfill command/job that walks posts with `media_type IS NOT NULL AND media_file_id
   IS NULL`, fetches the source message via Telethon, upserts `Media`, sets the link, and
   downloads the file (reusing `_ensure_media_file`).
3. Rewrite the media pipeline (storage, DTO, worker) before backfilling.

## Chosen

Option 2 as the primary backfill, with option 1 as a fallback for channels where the source
messages are no longer reachable. The existing insert path must be hardened so both insert and
update paths create/link/download media, and download errors must be recorded (not swallowed)
so the backfill is observable. Option 3 is deferred until the backfill proves the current
storage/DTO contract is sufficient.

## Reason

A targeted backfill is faster, safer, and reversible than a full re-sync, and it preserves the
existing media storage/URL contract (`/api/v1/media/{file_id}`, DTO excludes `storage_path`).
It also avoids duplicate Telegram downloads and unintended history rewrites.

## Trade-offs / risks

- Backfill needs Telegram access and may hit FloodWait; it must be job-based, lease-aware, and
  resumable.
- Source messages may be deleted/private; those posts must remain readable as text with a
  "media unavailable" state, not broken images.
- A full re-sync could rewrite edited/deleted history; prefer targeted backfill.

## Consequences

- Phase 2 must add a backfill job/script, tests for insert-vs-update media linking, and a
  "media unavailable" state.
- The audit's media section is updated with the verified counts.

## Related

- docs/PROJECT_AUDIT.md §7
- app/telegram/sync.py (`_upsert_media_reference`, `_ensure_media_file`)
- app/api/v1/media.py, app/schemas/media.py (`MediaDTO`)