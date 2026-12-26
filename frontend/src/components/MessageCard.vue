<script setup lang="ts">
import { computed, ref } from "vue"
import type { Media, Post } from "@/api/client"
import RichText from "@/components/ui/RichText.vue"
import Badge from "@/components/ui/Badge.vue"
import Avatar from "@/components/ui/Avatar.vue"
import Icon from "@/components/Icon.vue"
import MediaLightbox from "@/components/MediaLightbox.vue"

const props = defineProps<{ post: Post }>()
const emit = defineEmits<{
  (e: "bookmark", post: Post): void
  (e: "read", post: Post, isRead: boolean): void
}>()

const apiBase = () => import.meta.env.VITE_API_BASE || "/api/v1"
const mediaUrlFor = (media: Media | null): string =>
  media?.file_id ? `${apiBase()}/media/${encodeURIComponent(media.file_id)}` : ""

const mediaList = computed<Media[]>(() => {
  if (props.post.media_items?.length) return props.post.media_items
  if (props.post.media_list?.length) return props.post.media_list
  return props.post.media ? [props.post.media] : []
})

const primaryMedia = computed<Media | null>(() => props.post.media ?? mediaList.value[0] ?? null)

const isImageMedia = (media: Media): boolean =>
  Boolean(media.mime_type?.startsWith("image")) || props.post.media_type === "photo"

const imageItems = computed<Media[]>(() => mediaList.value.filter(isImageMedia))
const hasGallery = computed(
  () => mediaList.value.length > 1 && mediaList.value.every(isImageMedia),
)

const isImage = computed(
  () =>
    primaryMedia.value !== null &&
    (props.post.media_type === "photo" ||
      Boolean(props.post.media_type?.startsWith("image")) ||
      Boolean(primaryMedia.value.mime_type?.startsWith("image"))),
)
const isVideo = computed(
  () =>
    props.post.media_type === "video" || Boolean(props.post.media_type?.startsWith("video")),
)
const isAudio = computed(
  () =>
    props.post.media_type === "audio" ||
    props.post.media_type === "voice" ||
    Boolean(props.post.media_type?.startsWith("audio")),
)

const sizeKb = (media: Media | null): string => {
  if (!media) return ""
  return `${Math.max(0, Math.round(media.size_bytes / 1024))} KB`
}

const imageAspect = (media: Media | null): string | undefined => {
  const w = media?.width
  const h = media?.height
  if (w && h) return `${w / h}`
  return undefined
}

const duration = (media: Media | null): string => {
  const s = media?.duration_sec
  if (s == null) return ""
  const m = Math.floor(s / 60)
  const sec = s % 60
  return `${m}:${String(sec).padStart(2, "0")}`
}

function timeAgo(iso: string): string {
  const t = new Date(iso)
  if (Number.isNaN(t.getTime())) return ""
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

const bookmarkLabel = computed(() => (props.post.is_bookmarked ? "Remove bookmark" : "Add bookmark"))
const readLabel = computed(() => (props.post.is_read ? "Mark as unread" : "Mark as read"))
const hasText = computed(() => Boolean(props.post.content && props.post.content.trim()))
const mediaError = ref<string | null>(null)

const lightboxOpen = ref(false)
const lightboxItems = ref<{ src: string; alt: string; title?: string; type?: string }[]>([])
const lightboxIndex = ref(0)

function openInTelegram() {
  if (props.post.tg_link) window.open(props.post.tg_link, "_blank", "noopener,noreferrer")
}

function openLightboxForGallery(index: number) {
  mediaError.value = null
  lightboxItems.value = imageItems.value.map((m) => ({
    src: mediaUrlFor(m),
    alt: m.original_name || "image",
    title: m.original_name ?? undefined,
    type: "image",
  }))
  lightboxIndex.value = index
  lightboxOpen.value = true
}

function openLightbox() {
  if (!primaryMedia.value) return
  mediaError.value = null
  const src = mediaUrlFor(primaryMedia.value)
  const mime = primaryMedia.value.mime_type || ""
  const type = mime.startsWith("video") || isVideo.value ? "video" : "image"
  lightboxItems.value = [
    {
      src,
      alt: primaryMedia.value.original_name || "media",
      title: primaryMedia.value.original_name ?? undefined,
      type,
    },
  ]
  lightboxIndex.value = 0
  lightboxOpen.value = true
}

function closeLightbox() {
  lightboxOpen.value = false
}

function onLightboxError(src: string) {
  mediaError.value = src
}

function onImgError(src: string) {
  mediaError.value = src
}

function onVideoError() {
  mediaError.value = mediaUrlFor(primaryMedia.value)
}

function onAudioError() {
  mediaError.value = mediaUrlFor(primaryMedia.value)
}
</script>

<template>
  <article
    data-feed-card
    :data-feed-key="`${post.channel_id}:${post.message_id}`"
    tabindex="0"
    class="group relative overflow-hidden rounded-card border transition-colors duration-base"
    :class="
      post.is_read
        ? 'border-surface-800 bg-surface-900/40 hover:border-surface-700'
        : 'border-accent/40 bg-surface-900 shadow-sm hover:border-accent/60'
    "
  >
    <div v-if="!post.is_read" class="absolute inset-y-0 start-0 w-1 bg-accent" aria-hidden="true"></div>
    <span v-if="!post.is_read" class="sr-only">Unread message.</span>

    <div class="p-4 sm:p-5">
      <!-- Header -->
      <div class="flex items-start gap-3">
        <Avatar :label="post.channel.title" size="md" class="mt-0.5" />
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span class="truncate text-sm font-semibold text-surface-100">{{ post.channel.title }}</span>
            <Badge v-if="post.channel.category_name" variant="info" size="sm">{{ post.channel.category_name }}</Badge>
            <span class="text-xs text-surface-500">{{ timeAgo(post.sent_at) }}</span>
          </div>
          <div v-if="post.channel.username" class="mt-0.5 truncate text-xs text-surface-500">
            @{{ post.channel.username }}
          </div>
        </div>

        <!-- Actions -->
        <div class="flex shrink-0 items-center gap-0.5">
          <button
            type="button"
            class="grid h-8 w-8 place-items-center rounded-button transition-colors"
            :class="post.is_bookmarked ? 'text-yellow-400 hover:bg-yellow-400/10' : 'text-surface-500 hover:bg-surface-800 hover:text-surface-200'"
            :aria-pressed="post.is_bookmarked"
            :aria-label="bookmarkLabel"
            :title="bookmarkLabel"
            @click="emit('bookmark', post)"
          >
            <Icon name="bookmark" :size="18" />
          </button>
          <button
            type="button"
            class="grid h-8 w-8 place-items-center rounded-button transition-colors"
            :class="post.is_read ? 'text-surface-500 hover:bg-surface-800 hover:text-surface-200' : 'text-accent hover:bg-accent/10'"
            :aria-pressed="post.is_read"
            :aria-label="readLabel"
            :title="readLabel"
            @click="emit('read', post, !post.is_read)"
          >
            <Icon :name="post.is_read ? 'eye' : 'check'" :size="18" />
          </button>
          <button
            v-if="post.tg_link"
            type="button"
            class="grid h-8 w-8 place-items-center rounded-button text-surface-500 transition-colors hover:bg-surface-800 hover:text-surface-200"
            aria-label="Open in Telegram"
            title="Open in Telegram"
            @click="openInTelegram"
          >
            <Icon name="external" :size="18" />
          </button>
        </div>
      </div>

      <!-- Content -->
      <div class="mt-3">
        <RichText v-if="hasText" :content="post.content" />
        <div v-else-if="mediaList.length" class="text-sm italic text-surface-400">Media message</div>
      </div>

      <!-- Media -->
      <div v-if="mediaList.length && primaryMedia" class="mt-3 overflow-hidden rounded-lg border border-surface-800 bg-surface-950">
        <!-- Album / gallery -->
        <div
          v-if="hasGallery"
          class="grid gap-1"
          :class="imageItems.length === 2 ? 'grid-cols-2' : 'grid-cols-2 sm:grid-cols-3'"
        >
          <button
            v-for="(m, index) in imageItems"
            :key="m.file_id"
            type="button"
            class="relative block aspect-square w-full overflow-hidden bg-surface-900"
            :aria-label="`Enlarge image ${index + 1} of ${imageItems.length}`"
            @click="openLightboxForGallery(index)"
          >
            <img
              :src="mediaUrlFor(m)"
              :alt="m.original_name || `image ${index + 1}`"
              class="h-full w-full object-cover"
              loading="lazy"
              decoding="async"
              @error="onImgError(mediaUrlFor(m))"
            />
            <div
              v-if="mediaError === mediaUrlFor(m)"
              class="absolute inset-0 flex items-center justify-center bg-surface-950 text-xs text-surface-500"
            >
              Media unavailable
            </div>
          </button>
        </div>

        <!-- Single Image -->
        <div v-else-if="isImage" class="relative">
          <button
            type="button"
            class="block w-full"
            :aria-label="`Enlarge image: ${primaryMedia.original_name || 'image'}`"
            @click="openLightbox"
          >
            <img
              :src="mediaUrlFor(primaryMedia)"
              :alt="primaryMedia.original_name || 'image'"
              :width="primaryMedia.width ?? undefined"
              :height="primaryMedia.height ?? undefined"
              :style="{ aspectRatio: imageAspect(primaryMedia) }"
              class="max-h-[28rem] w-full object-cover"
              loading="lazy"
              decoding="async"
              @error="onImgError(mediaUrlFor(primaryMedia))"
            />
          </button>
          <div v-if="mediaError" class="absolute inset-0 flex items-center justify-center bg-surface-950 text-xs text-surface-500">
            Media unavailable
          </div>
        </div>

        <!-- Video -->
        <div v-else-if="isVideo" class="relative">
          <button
            type="button"
            class="absolute top-2 end-2 h-8 w-8 place-items-center rounded-full bg-black/40 text-surface-200 hover:bg-black/60 transition-colors"
            :aria-label="`Enlarge video: ${primaryMedia.original_name || 'video'}`"
            title="Enlarge video"
            @click="openLightbox"
          >
            <Icon name="external" :size="16" />
          </button>
          <video
            :src="mediaUrlFor(primaryMedia)"
            class="max-h-[28rem] w-full bg-surface-950"
            controls
            preload="metadata"
            poster=""
            @error="onVideoError"
          ></video>
          <div v-if="mediaError" class="absolute inset-0 flex items-center justify-center bg-surface-950 text-xs text-surface-500">
            Video unavailable
          </div>
        </div>

        <!-- Audio / Voice -->
        <div v-else-if="isAudio" class="relative">
          <audio
            :src="mediaUrlFor(primaryMedia)"
            class="w-full p-2"
            controls
            preload="none"
            @error="onAudioError"
          ></audio>
          <div v-if="mediaError" class="absolute inset-0 flex items-center justify-center bg-surface-950 text-xs text-surface-500">
            Audio unavailable
          </div>
        </div>

        <!-- Document -->
        <a
          v-else
          :href="mediaUrlFor(primaryMedia)"
          target="_blank"
          rel="noopener noreferrer"
          class="flex items-center gap-3 p-3 text-sm text-surface-200 transition-colors hover:bg-surface-800"
        >
          <span class="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-surface-800 text-surface-300">
            <Icon name="file" :size="18" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block truncate">{{ primaryMedia.original_name || post.media_type || "File" }}</span>
            <span class="text-xs text-surface-500">{{ sizeKb(primaryMedia) }}{{ duration(primaryMedia) ? ` · ${duration(primaryMedia)}` : "" }}</span>
          </span>
        </a>
      </div>

      <!-- Footer -->
      <div class="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-surface-800/60 pt-3">
        <div class="flex items-center gap-3 text-xs text-surface-500">
          <span v-if="post.views" class="inline-flex items-center gap-1">
            <Icon name="eye" :size="14" /> {{ post.views }}
          </span>
          <span v-if="post.forwards" class="inline-flex items-center gap-1">
            <Icon name="arrow" :size="14" /> {{ post.forwards }}
          </span>
          <span v-if="post.replies" class="inline-flex items-center gap-1">
            <Icon name="mail" :size="14" /> {{ post.replies }}
          </span>
        </div>
        <a
          v-if="post.tg_link"
          :href="post.tg_link"
          target="_blank"
          rel="noopener noreferrer"
          class="text-xs text-accent hover:underline"
        >
          Open in Telegram
        </a>
      </div>
    </div>
  </article>

  <!-- Image lightbox -->
  <MediaLightbox
    v-model:open="lightboxOpen"
    :items="lightboxItems"
    :index="lightboxIndex"
    @update:open="closeLightbox"
    @error="onLightboxError"
  />
</template>
