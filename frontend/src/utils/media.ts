import type { Media, Post } from "@/api/client"

export function postMediaList(post: Post): Media[] {
  if (post.media_items?.length) return post.media_items
  if (post.media_list?.length) return post.media_list
  return post.media ? [post.media] : []
}

export function mediaUrlFor(media: Media | null | undefined): string {
  if (!media?.file_id) return ""
  const apiBase = import.meta.env.VITE_API_BASE || "/api/v1"
  return `${apiBase}/media/${encodeURIComponent(media.file_id)}`
}

export function isImageMedia(media: Media, post?: Post): boolean {
  if (media.mime_type?.startsWith("image")) return true
  return post?.media_type === "photo"
}

export function isVideoMedia(media: Media, post?: Post): boolean {
  if (media.mime_type?.startsWith("video")) return true
  return post?.media_type === "video" || Boolean(post?.media_type?.startsWith("video"))
}

export function isAudioMedia(media: Media, post?: Post): boolean {
  if (media.mime_type?.startsWith("audio")) return true
  return (
    post?.media_type === "audio" ||
    post?.media_type === "voice" ||
    Boolean(post?.media_type?.startsWith("audio"))
  )
}

/** Only render avatar sources that are same-origin paths or inline data URIs. */
export function safeAvatarUrl(url: string | null | undefined): string | undefined {
  if (!url) return undefined
  if (url.startsWith("/") || url.startsWith("data:image/")) return url
  return undefined
}
