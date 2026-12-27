<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { useI18n } from "vue-i18n"
import type { Media, Post } from "@/api/client"
import Icon from "@/components/Icon.vue"
import MediaLightbox from "@/components/MediaLightbox.vue"
import { useUiStore } from "@/stores/ui"
import { formatNumber } from "@/utils/format"
import {
  isAudioMedia,
  isImageMedia,
  isVideoMedia,
  mediaUrlFor,
  postMediaList,
} from "@/utils/media"

const props = withDefaults(
  defineProps<{
    post: Post
    variant?: "lead" | "article" | "sheet"
  }>(),
  { variant: "article" },
)

const { t } = useI18n()
const ui = useUiStore()

const failed = ref<Record<string, boolean>>({})
const lightboxOpen = ref(false)
const lightboxIndex = ref(0)
const naturalTall = ref(false)

watch(
  () => [props.post.channel_id, props.post.message_id] as const,
  () => {
    failed.value = {}
    naturalTall.value = false
  },
)

const media = computed<Media[]>(() => postMediaList(props.post))
const imageItems = computed(() => media.value.filter((m) => isImageMedia(m, props.post)))
const primary = computed<Media | null>(() => media.value[0] ?? null)
const singleImage = computed(() => media.value.length === 1 && imageItems.value.length === 1)
const gallery = computed(() => media.value.length > 1 && imageItems.value.length === media.value.length)

// Prefer stored dimensions; fall back to the natural size once the image loads
// because web-scraped media often has no width/height metadata.
const tall = computed(() => {
  const m = primary.value
  if (m?.width && m?.height) return m.height / m.width > 1.05
  return naturalTall.value
})

function onSingleLoad(event: Event) {
  const img = event.target as HTMLImageElement | null
  if (!img?.naturalWidth || !img.naturalHeight) return
  naturalTall.value = img.naturalHeight / img.naturalWidth > 1.05
}

const altFor = (m: Media, index: number) =>
  m.original_name || t("feed.imgAlt", { index: formatNumber(index + 1, ui.locale) })

const lightboxItems = computed(() =>
  imageItems.value
    .map((m, index) => ({
      src: mediaUrlFor(m),
      alt: altFor(m, index),
      title: m.original_name ?? undefined,
      type: "image",
    }))
    .filter((item) => item.src),
)

function openLightbox(index: number) {
  lightboxIndex.value = index
  lightboxOpen.value = true
}

function markFailed(m: Media) {
  if (m.file_id) failed.value = { ...failed.value, [m.file_id]: true }
}

function hasFailed(m: Media): boolean {
  return Boolean(m.file_id && failed.value[m.file_id])
}

function sizeLabel(m: Media): string {
  const kb = Math.max(0, Math.round(m.size_bytes / 1024))
  return `${formatNumber(kb, ui.locale)} KB`
}

const lightboxLabels = computed(() => ({
  title: t("mediaLightbox.title"),
  previous: t("mediaLightbox.previous"),
  next: t("mediaLightbox.next"),
  close: t("mediaLightbox.close"),
  unable: t("mediaLightbox.unable"),
  loading: t("mediaLightbox.loading"),
}))

function durationLabel(m: Media): string {
  const s = m.duration_sec
  if (s == null) return ""
  const mins = Math.floor(s / 60)
  const sec = s % 60
  const secText = formatNumber(sec, ui.locale).padStart(2, ui.locale === "fa" ? "۰" : "0")
  return `${formatNumber(mins, ui.locale)}:${secText}`
}
</script>

<template>
  <div v-if="media.length && primary" class="tf-media" :class="`tf-media--${variant}`">
    <div v-if="gallery" class="tf-gallery">
      <button
        v-for="(m, index) in imageItems"
        :key="m.file_id || index"
        type="button"
        class="tf-gallery-item"
        :aria-label="altFor(m, index)"
        @click="openLightbox(index)"
      >
        <img
          :src="mediaUrlFor(m)"
          :alt="altFor(m, index)"
          :width="m.width ?? undefined"
          :height="m.height ?? undefined"
          loading="lazy"
          decoding="async"
          @error="markFailed(m)"
        />
        <span v-if="hasFailed(m)" class="tf-media-error">{{ t("feed.mediaUnavailable") }}</span>
      </button>
    </div>

    <figure v-else-if="singleImage" class="tf-figure" :class="{ 'is-tall': tall }">
      <button
        type="button"
        class="tf-figure-btn"
        :aria-label="altFor(imageItems[0], 0)"
        @click="openLightbox(0)"
      >
        <img
          :src="mediaUrlFor(imageItems[0])"
          :alt="altFor(imageItems[0], 0)"
          :width="imageItems[0].width ?? undefined"
          :height="imageItems[0].height ?? undefined"
          loading="lazy"
          decoding="async"
          @load="onSingleLoad"
          @error="markFailed(imageItems[0])"
        />
        <span v-if="hasFailed(imageItems[0])" class="tf-media-error">{{ t("feed.mediaUnavailable") }}</span>
      </button>
    </figure>

    <div v-else-if="isVideoMedia(primary, post)" class="tf-video">
      <span class="tf-media-type">{{ t("feed.video") }}</span>
      <video
        :src="mediaUrlFor(primary)"
        controls
        preload="metadata"
        playsinline
        @error="markFailed(primary)"
      ></video>
      <span v-if="hasFailed(primary)" class="tf-media-error">{{ t("feed.videoUnavailable") }}</span>
    </div>

    <div v-else-if="isAudioMedia(primary, post)" class="tf-audio">
      <span class="tf-media-type">
        {{ post.media_type === "voice" ? t("feed.voice") : t("feed.audio") }}
        <template v-if="durationLabel(primary)"> · {{ durationLabel(primary) }}</template>
      </span>
      <audio
        :src="mediaUrlFor(primary)"
        controls
        preload="none"
        @error="markFailed(primary)"
      ></audio>
      <span v-if="hasFailed(primary)" class="tf-media-error">{{ t("feed.audioUnavailable") }}</span>
    </div>

    <a
      v-else
      class="tf-file"
      :href="mediaUrlFor(primary)"
      target="_blank"
      rel="noopener noreferrer"
    >
      <span class="tf-file-icon" aria-hidden="true"><Icon name="file" :size="19" /></span>
      <span class="tf-file-meta">
        <span class="tf-file-name">{{ primary.original_name || post.media_type || t("feed.fileType") }}</span>
        <span class="tf-file-size">{{ sizeLabel(primary) }}</span>
      </span>
    </a>

    <MediaLightbox
      v-model:open="lightboxOpen"
      :items="lightboxItems"
      :index="lightboxIndex"
      :labels="lightboxLabels"
      :locale="ui.locale"
    />
  </div>
</template>
