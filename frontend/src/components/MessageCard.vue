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

function mediaUrl(post: Post): string {
  return `/media/${post.media?.file_id ?? ""}`
}

function linkFor(post: Post): string {
  return post.tg_link ?? ""
}
</script>

<template>
  <article
    class="rounded-card border border-surface-800 bg-surface-900 p-4 transition-colors hover:border-surface-700"
    :class="{ 'opacity-75': !post.is_read }"
  >
    <div class="flex items-start justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2">
        <div class="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-surface-700 text-xs font-semibold">
          {{ post.channel.title.charAt(0).toUpperCase() }}
        </div>
        <div class="min-w-0">
          <div class="truncate text-sm font-medium">{{ post.channel.title }}</div>
          <div class="flex items-center gap-2 text-xs text-surface-400">
            <span v-if="post.channel.category_name" class="rounded bg-surface-800 px-1.5 py-0.5">{{ post.channel.category_name }}</span>
            <span>{{ timeAgo(post.sent_at) }}</span>
          </div>
        </div>
      </div>

      <div class="flex shrink-0 items-center gap-1">
        <button
          @click="emit('bookmark', post)"
          class="rounded-lg p-1.5 text-lg"
          :class="post.is_bookmarked ? 'text-yellow-400' : 'text-surface-500 hover:text-surface-300'"
          :title="post.is_bookmarked ? 'Unbookmark' : 'Bookmark'"
        >
          {{ post.is_bookmarked ? "★" : "☆" }}
        </button>
        <button
          @click="emit('read', post, !post.is_read)"
          class="rounded-lg p-1.5 text-sm"
          :class="post.is_read ? 'text-surface-500' : 'text-accent-dark'"
          :title="post.is_read ? 'Mark unread' : 'Mark read'"
        >
          {{ post.is_read ? "✓" : "○" }}
        </button>
      </div>
    </div>

    <div class="mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed text-surface-200">
      {{ post.content }}
    </div>

    <div v-if="post.media" class="mt-3">
      <img
        v-if="post.media_type && post.media_type.startsWith('image')"
        :src="mediaUrl(post)"
        alt="media"
        class="max-h-80 w-full rounded-lg border border-surface-800 object-contain"
        loading="lazy"
      />
      <a
        v-else
        :href="mediaUrl(post)"
        target="_blank"
        rel="noopener noreferrer"
        class="inline-block rounded-lg border border-surface-800 px-3 py-2 text-sm text-accent-dark"
      >
        {{ post.media_type || "media" }} · {{ Math.round(post.media.size_bytes / 1024) }} KB
      </a>
    </div>

    <div class="mt-3 flex items-center justify-between">
      <a
        :href="linkFor(post)"
        target="_blank"
        rel="noopener noreferrer"
        class="text-xs text-accent-dark hover:underline"
      >
        Open in Telegram ↗
      </a>
      <div class="text-xs text-surface-500">
        <span v-if="post.views">👁 {{ post.views }}</span>
        <span v-if="post.forwards" class="ml-2">↗ {{ post.forwards }}</span>
        <span v-if="post.replies" class="ml-2">💬 {{ post.replies }}</span>
      </div>
    </div>
  </article>
</template>
