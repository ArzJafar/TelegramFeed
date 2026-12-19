<script setup lang="ts">
import type { Post } from "@/api/client"

const props = defineProps<{ post: Post }>()
const emit = defineEmits<{
  (e: "bookmark", post: Post): void
  (e: "read", post: Post, isRead: boolean): void
}>()

function timeAgo(iso: string): string {
  const t = new Date(iso)
  const diff = Date.now() - t.getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return "just now"
  if (mins < 60) return `${mins}m ago`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days}d ago`
  return t.toLocaleDateString()
}

function apiBase(): string {
  return import.meta.env.VITE_API_BASE || "/api/v1"
}

function mediaUrl(post: Post): string {
  const fileId = post.media?.file_id
  if (!fileId) return ""
  return `${apiBase()}/media/${encodeURIComponent(fileId)}`
}

function isImage(post: Post): boolean {
  return Boolean(post.media_type && post.media_type.startsWith("image"))
}
function isVideo(post: Post): boolean {
  return Boolean(post.media_type && post.media_type.startsWith("video"))
}
function isAudio(post: Post): boolean {
  return Boolean(post.media_type && post.media_type.startsWith("audio"))
}

function linkFor(post: Post): string {
  return post.tg_link ?? ""
}

function sizeKb(post: Post): string {
  if (!post.media) return ""
  return Math.max(0, Math.round(post.media.size_bytes / 1024)).toString() + " KB"
}

function bookmarkLabel(post: Post): string {
  return post.is_bookmarked ? "Unbookmark" : "Bookmark"
}

function readLabel(post: Post): string {
  return post.is_read ? "Mark unread" : "Mark read"
}
</script>

<template>
  <article
    class="rounded-card border p-4 transition-colors hover:border-surface-700"
    :class="{
      'border-accent bg-surface-900': !post.is_read,
      'border-surface-800 bg-surface-900/50': post.is_read,
    }"
  >
    <div class="flex items-start justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2">
        <div class="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-surface-700 text-xs font-semibold">
          {{ post.channel.title.charAt(0).toUpperCase() }}
        </div>
        <div class="min-w-0">
          <div
            class="truncate text-sm font-medium"
            :class="post.is_read ? 'text-surface-400' : 'text-surface-100'"
          >
            {{ post.channel.title }}
          </div>
          <div class="flex items-center gap-2 text-xs text-surface-500">
            <span v-if="post.channel.category_name" class="rounded bg-surface-800 px-1.5 py-0.5">
              {{ post.channel.category_name }}
            </span>
            <span class="text-surface-500">{{ timeAgo(post.sent_at) }}</span>
          </div>
          <span v-if="!post.is_read" class="inline-block mt-1 h-2 w-2 rounded-full bg-accent" aria-label="unread"></span>
        </div>
      </div>

      <div class="flex shrink-0 items-center gap-1">
        <button
          @click="emit('bookmark', post)"
          class="rounded-lg p-1.5 text-lg"
          :class="post.is_bookmarked ? 'text-yellow-400' : 'text-surface-500 hover:text-surface-300'"
          :aria-pressed="post.is_bookmarked"
          :title="bookmarkLabel(post)"
          :aria-label="bookmarkLabel(post)"
        >
          {{ post.is_bookmarked ? "★" : "☆" }}
        </button>
        <button
          @click="emit('read', post, !post.is_read)"
          class="rounded-lg p-1.5 text-sm"
          :class="post.is_read ? 'text-surface-500' : 'text-accent-dark'"
          :aria-pressed="post.is_read"
          :title="readLabel(post)"
          :aria-label="readLabel(post)"
        >
          {{ post.is_read ? "✓" : "○" }}
        </button>
      </div>
    </div>

    <div class="mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed" :class="post.is_read ? 'text-surface-500' : 'text-surface-200'">
      <div v-if="!post.content.trim() && post.media" class="text-xs text-surface-500 italic">Media message</div>
      <div v-else>{{ post.content }}</div>
    </div>

    <div v-if="post.media" class="mt-3">
      <img
        v-if="isImage(post)"
        :src="mediaUrl(post)"
        :alt="post.media.original_name || 'media'"
        class="max-h-80 w-full rounded-lg border border-surface-800 object-contain"
        loading="lazy"
        decoding="async"
        onerror="this.style.display='none'"
      />
      <video
        v-else-if="isVideo(post)"
        :src="mediaUrl(post)"
        class="max-h-80 w-full rounded-lg border border-surface-800 object-contain bg-surface-950"
        controls
        preload="none"
        poster=""
      >
        <p class="text-surface-500 text-sm">Your browser does not support the video tag.</p>
      </video>
      <audio
        v-else-if="isAudio(post)"
        :src="mediaUrl(post)"
        class="w-full rounded-lg border border-surface-800 bg-surface-950"
        controls
        preload="none"
      >
        <p class="text-surface-500 text-sm">Your browser does not support the audio tag.</p>
      </audio>
      <a
        v-else
        :href="mediaUrl(post)"
        target="_blank"
        rel="noopener noreferrer"
        class="inline-block rounded-lg border border-surface-800 px-3 py-2 text-sm text-accent-dark"
      >
        {{ post.media.original_name || post.media_type || "media" }} · {{ sizeKb(post) }}
      </a>
    </div>

    <div class="mt-3 flex items-center justify-between">
      <a
        v-if="linkFor(post)"
        :href="linkFor(post)"
        target="_blank"
        rel="noopener noreferrer"
        class="text-xs text-accent-dark hover:underline"
      >
        Open in Telegram ↗
      </a>
      <div class="flex items-center gap-3 text-xs text-surface-500">
        <span v-if="post.views">👁 {{ post.views }}</span>
        <span v-if="post.forwards" class="ml-2">↗ {{ post.forwards }}</span>
        <span v-if="post.replies" class="ml-2">💬 {{ post.replies }}</span>
      </div>
    </div>
  </article>
</template>
