<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue"
import { useI18n } from "vue-i18n"
import type { Channel, Category, Post } from "@/api/client"
import BaseDialog from "@/components/base/BaseDialog.vue"
import Icon from "@/components/Icon.vue"
import ShortcutHints from "@/components/ShortcutHints.vue"
import FeedArticle from "@/components/feed/FeedArticle.vue"
import FeedMedia from "@/components/feed/FeedMedia.vue"
import FeedMoreDialog from "@/components/feed/FeedMoreDialog.vue"
import type { FeedCounts, FeedViewMode } from "@/components/feed/types"
import { useUiStore } from "@/stores/ui"
import { formatDate, formatJalaliDate, formatNumber, formatTime } from "@/utils/format"
import { isImageMedia, postMediaList, safeAvatarUrl } from "@/utils/media"
import { derivePostContent, type DerivedPostContent } from "@/utils/postContent"

const props = defineProps<{
  posts: Post[]
  channels: Channel[]
  categories: Category[]
  selectedPost: Post | null
  selectedKey: string | null
  view: FeedViewMode
  channelId: number | null
  categoryId: number | null
  heading: string
  counts: FeedCounts
  loading: boolean
  loadingMore: boolean
  error: string | null
  emptyTitle: string
  emptyBody: string
  hasMore: boolean
  metaLoading: boolean
  metaError: string | null
  readerOpen: boolean
}>()

const emit = defineEmits<{
  (e: "select", post: Post): void
  (e: "update:readerOpen", value: boolean): void
  (e: "view", view: FeedViewMode): void
  (e: "channel", id: number | null): void
  (e: "category", id: number | null): void
  (e: "load-more"): void
  (e: "retry"): void
  (e: "retry-meta"): void
  (e: "reset"): void
  (e: "bookmark", post: Post): void
  (e: "read", post: Post, isRead: boolean): void
  (e: "start-review"): void
  (e: "mark-all"): void
  (e: "search"): void
  (e: "appearance"): void
}>()

const { t } = useI18n()
const ui = useUiStore()

const expanded = ref(false)
const moreOpen = ref(false)
const channelsOpen = ref(false)
const readerDialog = ref<HTMLDialogElement | null>(null)
let previousRootOverflow = ""

const channelMap = computed(() => new Map(props.channels.map((c) => [c.id, c])))
const derivedCache = new Map<string, DerivedPostContent>()
function derivedFor(post: Post): DerivedPostContent {
  const key = post.content
  const cached = derivedCache.get(key)
  if (cached) return cached
  const value = derivePostContent(post.content)
  if (derivedCache.size > 300) derivedCache.clear()
  derivedCache.set(key, value)
  return value
}

const postKey = (post: Post) => `${post.channel_id}:${post.message_id}`
const initialFor = (title: string) => [...(title || "?")][0] ?? "?"

function avatarFor(post: Post): string | undefined {
  return safeAvatarUrl(channelMap.value.get(post.channel_id)?.avatar_url)
}

function thumbFor(post: Post) {
  const first = postMediaList(post).find((m) => isImageMedia(m, post))
  if (!first?.file_id) return ""
  const apiBase = import.meta.env.VITE_API_BASE || "/api/v1"
  return `${apiBase}/media/${encodeURIComponent(first.file_id)}`
}

function excerptFor(post: Post): string {
  return derivedFor(post).previewText ?? ""
}

function mediaOnlyLabel(post: Post): string {
  const list = postMediaList(post)
  if (!list.length) return ""
  if (list.length > 1) {
    return t("common.imagesCount", { count: formatNumber(list.length, ui.locale) })
  }
  return t("common.mediaOnly")
}

const lead = computed<Post | null>(() => props.posts[0] ?? null)
const rest = computed<Post[]>(() => props.posts.slice(1))
const visibleStories = computed<Post[]>(() =>
  expanded.value ? rest.value : rest.value.slice(0, 6),
)

const todayDate = computed(() => {
  const d = new Date()
  if (ui.locale === "fa") {
    return formatJalaliDate(d, ui.locale, {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    })
  }
  // English uses the Gregorian calendar.
  return formatDate(d, ui.locale, {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  })
})
const todayGregorian = computed(() => {
  if (ui.locale !== "fa") return ""
  try {
    return new Intl.DateTimeFormat("fa-IR-u-ca-gregory", {
      year: "numeric",
      month: "long",
      day: "numeric",
    }).format(new Date())
  } catch {
    return ""
  }
})

function postDate(post: Post): string {
  return formatJalaliDate(post.sent_at, ui.locale, { month: "short", day: "numeric" })
}
function postTime(post: Post): string {
  return formatTime(post.sent_at, ui.locale)
}

const etaMinutes = computed(() => Math.max(1, Math.round(props.counts.unread * 0.7)))

const themeActionLabel = computed(() =>
  ui.resolvedTheme === "dark" ? t("common.switchToLight") : t("common.switchToDark"),
)

const topic = computed(() => {
  if (props.channelId != null) return "channel"
  if (props.categoryId != null) return `cat:${props.categoryId}`
  if (props.view === "bookmarked") return "bm"
  if (props.view === "unread") return "unread"
  return "all"
})

const topicButtons = computed(() => [
  { id: "all", label: t("common.all") },
  ...props.categories.map((cat) => ({ id: `cat:${cat.id}`, label: cat.name })),
  { id: "bm", label: t("nav.bookmarks") },
])

function setTopic(id: string) {
  if (id === "all") emit("reset")
  else if (id === "bm") emit("view", "bookmarked")
  else if (id.startsWith("cat:")) {
    const catId = Number(id.slice(4))
    if (Number.isFinite(catId)) emit("category", catId)
  }
}

function setChannel(id: number | null) {
  emit("channel", id)
}

function openPost(post: Post) {
  emit("select", post)
  emit("update:readerOpen", true)
}

function onCardKey(event: KeyboardEvent, post: Post) {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault()
    openPost(post)
  }
}

function onLeadKey(event: KeyboardEvent, post: Post) {
  if (event.target !== event.currentTarget) return
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault()
    openPost(post)
  }
}

function closeSheet() {
  emit("update:readerOpen", false)
}

function onSheetClose() {
  lockPageScroll(false)
  if (props.readerOpen) emit("update:readerOpen", false)
}

function onSheetClick(event: MouseEvent) {
  if (event.target === readerDialog.value) closeSheet()
}

function onSheetCancel(event: Event) {
  event.preventDefault()
  closeSheet()
}

function onMoreClick() {
  if (!expanded.value) {
    expanded.value = true
    if (props.hasMore) emit("load-more")
  } else {
    expanded.value = false
  }
}

function chooseChannel(id: number | null) {
  channelsOpen.value = false
  setChannel(id)
}

watch(
  () => [props.view, props.channelId, props.categoryId] as const,
  () => {
    expanded.value = false
  },
)

function lockPageScroll(locked: boolean) {
  if (typeof document === "undefined") return
  const root = document.documentElement
  if (locked) {
    if (root.style.overflow !== "hidden") previousRootOverflow = root.style.overflow
    root.style.overflow = "hidden"
  } else if (root.style.overflow === "hidden") {
    root.style.overflow = previousRootOverflow
  }
}

function syncSheet() {
  const dialog = readerDialog.value
  if (!dialog) return
  const shouldOpen = props.readerOpen && props.selectedPost !== null
  if (shouldOpen && !dialog.open) {
    dialog.showModal()
    lockPageScroll(true)
    dialog.querySelector<HTMLElement>(".front-sheet-scroll")?.scrollTo({ top: 0 })
    void nextTick(() => {
      const title = dialog.querySelector<HTMLElement>("#sheet-title")
      if (title) title.focus({ preventScroll: true })
      else dialog.focus({ preventScroll: true })
    })
  } else if (!shouldOpen && dialog.open) {
    dialog.close()
  }
  if (!shouldOpen) lockPageScroll(false)
}

watch(
  () => [props.readerOpen, props.selectedPost ? postKey(props.selectedPost) : null] as const,
  () => {
    syncSheet()
  },
  { flush: "post" },
)

watch(
  () => props.selectedKey,
  () => {
    if (readerDialog.value?.open) {
      readerDialog.value.querySelector<HTMLElement>(".front-sheet-scroll")?.scrollTo({ top: 0 })
    }
  },
  { flush: "post" },
)

onBeforeUnmount(() => {
  if (readerDialog.value?.open) readerDialog.value.close()
  lockPageScroll(false)
})

function channelCount(id: number): number {
  return props.counts.channels[id] ?? 0
}
</script>

<template>
  <div class="tf-front">
    <a class="tf-skip" href="#front-lead">{{ t("common.skipToContent") }}</a>

    <div class="front-frame">
      <header class="front-masthead">
        <div class="front-mast-row">
          <div class="front-mast-date">
            <span>{{ todayDate }}</span>
            <span class="dim">{{ todayGregorian }}</span>
          </div>
          <div class="front-mast-brand" :aria-label="t('common.appName')">
            {{ t("common.appName") }}
          </div>
          <div class="front-mast-tools">
            <button
              class="front-mast-search search"
              type="button"
              :aria-label="t('common.search')"
              @click="emit('search')"
            >
              <Icon name="search" :size="17" />
              <span>{{ t("common.search") }}</span>
              <kbd dir="ltr">/</kbd>
            </button>
            <button
              class="front-icon-btn"
              type="button"
              :aria-label="t('common.appearance')"
              @click="emit('appearance')"
            >
              <Icon name="settings" :size="19" />
            </button>
            <button
              class="front-icon-btn"
              type="button"
              :aria-label="themeActionLabel"
              @click="ui.toggleTheme()"
            >
              <svg class="ico-sun" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8" />
              </svg>
              <svg class="ico-moon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
                <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
              </svg>
            </button>
          </div>
        </div>
      </header>

      <div class="front-sectionbar">
        <nav class="front-topics" :aria-label="t('feed.title')">
          <button
            v-for="item in topicButtons"
            :key="item.id"
            type="button"
            :class="{ 'is-active': topic === item.id }"
            :aria-current="topic === item.id ? 'true' : undefined"
            @click="setTopic(item.id)"
          >
            {{ item.label }}
          </button>
        </nav>
        <div class="front-bar-meta">
          <span aria-live="polite">
            {{ t("feed.count", { count: formatNumber(posts.length, ui.locale) }) }}
          </span>
          <button
            class="front-text-link"
            type="button"
            :disabled="counts.unread === 0"
            @click="emit('mark-all')"
          >
            {{ t("common.markAllRead") }}
          </button>
        </div>
      </div>

      <div class="front-channel-strip" :aria-label="t('feed.channels')">
        <span class="front-strip-label">{{ t("feed.channels") }}</span>
        <button
          type="button"
          class="front-chan-chip"
          :class="{ 'is-active': channelId == null }"
          :aria-pressed="channelId == null"
          @click="setChannel(null)"
        >
          {{ t("feed.allChannels") }}
        </button>
        <button
          v-for="channel in channels"
          :key="channel.id"
          type="button"
          class="front-chan-chip"
          :class="{ 'is-active': channelId === channel.id }"
          :aria-pressed="channelId === channel.id"
          :title="channel.title"
          @click="setChannel(channel.id)"
        >
          <img
            v-if="safeAvatarUrl(channel.avatar_url)"
            :src="safeAvatarUrl(channel.avatar_url)"
            alt=""
            width="21"
            height="21"
            loading="lazy"
          />
          <span v-else class="front-avatar-dot front-avatar-dot--sm" aria-hidden="true">
            {{ initialFor(channel.title) }}
          </span>
          <span>{{ channel.title }}</span>
          <span v-if="channelCount(channel.id) > 0" class="mini-count">
            {{ formatNumber(channelCount(channel.id), ui.locale) }}
          </span>
        </button>
        <button
          v-if="metaError"
          type="button"
          class="front-text-link"
          @click="emit('retry-meta')"
        >
          {{ t("common.retry") }}
        </button>
      </div>

      <main class="front-page" id="front-lead">
        <div class="front-main-col">
          <div v-if="(loading || metaLoading) && !posts.length" class="front-skeletons" aria-busy="true">
            <div class="front-skeleton front-skeleton--lead" />
            <div class="front-skeleton-grid">
              <div v-for="n in 4" :key="n" class="front-skeleton" />
            </div>
          </div>

          <div v-else-if="error" class="front-empty" role="alert">
            <h2>{{ t("feed.errorTitle") }}</h2>
            <p>{{ error }}</p>
            <button type="button" class="front-btn front-btn-solid" @click="emit('retry')">
              {{ t("common.retry") }}
            </button>
          </div>

          <div v-else-if="!lead" class="front-empty">
            <h2>{{ emptyTitle }}</h2>
            <p>{{ emptyBody }}</p>
            <button type="button" class="front-btn front-btn-solid" @click="emit('reset')">
              {{ t("feed.showAll") }}
            </button>
          </div>

          <template v-else>
            <article
              class="front-lead"
              data-feed-card
              :data-feed-key="postKey(lead)"
              :data-focus="selectedKey === postKey(lead) ? 'true' : undefined"
              tabindex="-1"
              :aria-label="`${lead.is_read ? '' : t('post.unread') + ': '}${derivedFor(lead).title || excerptFor(lead) || mediaOnlyLabel(lead)} — ${lead.channel.title}`"
              @keydown="onLeadKey($event, lead)"
            >
              <div class="front-lead-kicker">
                <span class="flag">{{ t("feed.leadFlag") }}</span>
                <img
                  v-if="avatarFor(lead)"
                  :src="avatarFor(lead)"
                  alt=""
                  width="22"
                  height="22"
                />
                <span v-else class="front-avatar-dot front-avatar-dot--sm" aria-hidden="true">
                  {{ initialFor(lead.channel.title) }}
                </span>
                <b dir="auto">{{ lead.channel.title }}</b>
                <template v-if="lead.channel.category_name">
                  <i aria-hidden="true">·</i><span>{{ lead.channel.category_name }}</span>
                </template>
                <i aria-hidden="true">·</i>
                <span>
                  {{ postDate(lead) }} · {{ postTime(lead) }}
                  <template v-if="!lead.is_read"> · {{ t("common.fresh") }}</template>
                </span>
              </div>

              <h1 v-if="derivedFor(lead).title" class="front-lead-title">
                <button
                  type="button"
                  class="front-lead-title-btn"
                  dir="auto"
                  @click="openPost(lead)"
                >
                  {{ derivedFor(lead).title }}
                </button>
              </h1>

              <p
                v-if="excerptFor(lead)"
                class="front-lead-excerpt"
                :class="{ 'is-untitled': !derivedFor(lead).title }"
                dir="auto"
              >
                {{ excerptFor(lead) }}
              </p>
              <p v-else-if="!derivedFor(lead).title && mediaOnlyLabel(lead)" class="front-lead-media-label">
                <Icon name="image" :size="15" />
                {{ mediaOnlyLabel(lead) }}
              </p>

              <FeedMedia :post="lead" variant="lead" />

              <div class="front-lead-actions">
                <button
                  type="button"
                  class="front-btn front-btn-solid"
                  @click="openPost(lead)"
                >
                  {{ t("feed.readReport") }}
                </button>
                <button
                  type="button"
                  class="front-btn front-btn-line"
                  :class="{ 'is-bm': lead.is_bookmarked }"
                  :aria-pressed="lead.is_bookmarked"
                  @click="emit('bookmark', lead)"
                >
                  <Icon name="bookmark" :size="16" />
                  <span>{{ lead.is_bookmarked ? t("common.markedBookmark") : t("common.bookmark") }}</span>
                </button>
                <button
                  type="button"
                  class="front-btn front-btn-line"
                  :class="{ 'is-read': lead.is_read }"
                  :aria-pressed="lead.is_read"
                  @click="emit('read', lead, !lead.is_read)"
                >
                  <Icon name="check" :size="16" />
                  <span>{{ lead.is_read ? t("post.read") : t("common.markRead") }}</span>
                </button>
                <span class="spacer" />
                <a
                  v-if="lead.tg_link"
                  class="front-btn front-btn-quiet"
                  :href="lead.tg_link"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <Icon name="external" :size="15" />
                  <span>{{ t("feed.inTelegram") }}</span>
                </a>
              </div>
            </article>

            <section v-if="rest.length" class="front-more" aria-labelledby="front-more-title">
              <div class="front-more-head">
                <h2 id="front-more-title">{{ t("feed.moreStories") }}</h2>
                <span>{{ t("feed.moreCount", { count: formatNumber(rest.length, ui.locale) }) }}</span>
              </div>
              <div class="front-story-list">
                <article
                  v-for="(post, index) in visibleStories"
                  :key="postKey(post)"
                  data-feed-card
                  :data-feed-key="postKey(post)"
                  :data-focus="selectedKey === postKey(post) ? 'true' : undefined"
                  class="front-story"
                  :class="{
                    'is-read': post.is_read,
                    'is-current': selectedKey === postKey(post),
                  }"
                  role="button"
                  tabindex="0"
                  :aria-label="`${post.is_read ? '' : t('post.unread') + ': '}${derivedFor(post).title || excerptFor(post) || mediaOnlyLabel(post)} — ${post.channel.title}`"
                  @click="openPost(post)"
                  @keydown="onCardKey($event, post)"
                >
                  <div class="front-story-inner">
                    <span class="front-story-rank" aria-hidden="true">
                      {{ formatNumber(index + 2, ui.locale) }}
                    </span>
                    <div class="front-story-main">
                      <div class="front-story-meta">
                        <span class="front-unread-mark" aria-hidden="true" />
                        <img
                          v-if="avatarFor(post)"
                          :src="avatarFor(post)"
                          alt=""
                          width="18"
                          height="18"
                          loading="lazy"
                        />
                        <span v-else class="front-avatar-dot front-avatar-dot--xs" aria-hidden="true">
                          {{ initialFor(post.channel.title) }}
                        </span>
                        <b dir="auto">{{ post.channel.title }}</b>
                        <span v-if="post.channel.category_name">{{ post.channel.category_name }}</span>
                        <span>· {{ postDate(post) }} · {{ postTime(post) }}</span>
                        <span
                          v-if="post.is_bookmarked"
                          class="front-story-bm"
                          role="img"
                          :aria-label="t('common.bookmarked')"
                        >
                          <Icon name="bookmark" :size="13" />
                        </span>
                      </div>
                      <span
                        v-if="derivedFor(post).title"
                        class="front-story-title"
                        dir="auto"
                      >
                        {{ derivedFor(post).title }}
                      </span>
                      <p
                        v-if="excerptFor(post)"
                        class="front-story-dek"
                        :class="{ 'is-untitled': !derivedFor(post).title }"
                        dir="auto"
                      >
                        {{ excerptFor(post) }}
                      </p>
                      <span
                        v-else-if="!derivedFor(post).title && mediaOnlyLabel(post)"
                        class="front-story-media-label"
                      >
                        <Icon name="image" :size="13" />
                        {{ mediaOnlyLabel(post) }}
                      </span>
                    </div>
                    <img
                      v-if="thumbFor(post)"
                      class="front-story-thumb"
                      :src="thumbFor(post)"
                      alt=""
                      width="92"
                      height="70"
                      loading="lazy"
                      decoding="async"
                    />
                  </div>
                </article>
              </div>
              <button
                v-if="rest.length > 6 || hasMore || expanded"
                type="button"
                class="front-more-btn"
                @click="onMoreClick"
              >
                {{
                  expanded
                    ? t("feed.moreToggleLess")
                    : t("feed.moreToggleAll", { count: formatNumber(rest.length, ui.locale) })
                }}
              </button>
            </section>
          </template>
        </div>

        <aside class="front-rail" :aria-label="t('feed.channels')">
          <section class="front-rail-block" aria-labelledby="front-rail-channels">
            <h2 id="front-rail-channels">{{ t("feed.channels") }}</h2>
            <button
              v-for="channel in channels"
              :key="channel.id"
              type="button"
              class="front-rail-channel"
              :class="{ 'is-active': channelId === channel.id }"
              @click="setChannel(channel.id)"
            >
              <img
                v-if="safeAvatarUrl(channel.avatar_url)"
                :src="safeAvatarUrl(channel.avatar_url)"
                alt=""
                width="28"
                height="28"
                loading="lazy"
              />
              <span v-else class="front-avatar-dot" aria-hidden="true">
                {{ initialFor(channel.title) }}
              </span>
              <span class="name" dir="auto">{{ channel.title }}</span>
              <span class="num" :class="{ fresh: channelCount(channel.id) > 0 }">
                {{
                  channelCount(channel.id) > 0
                    ? t("feed.channelFresh", { count: formatNumber(channelCount(channel.id), ui.locale) })
                    : t("feed.channelRead")
                }}
              </span>
            </button>
            <button
              v-if="channelId != null"
              type="button"
              class="front-text-link rail-clear"
              @click="setChannel(null)"
            >
              {{ t("feed.showAllChannels") }}
            </button>
          </section>

          <section v-if="posts.length" class="front-rail-block" aria-labelledby="front-rail-latest">
            <h2 id="front-rail-latest">{{ t("feed.latest") }}</h2>
            <ol class="front-rail-latest">
              <li v-for="(post, index) in posts.slice(0, 5)" :key="postKey(post)">
                <button type="button" @click="openPost(post)">
                  <span class="n" aria-hidden="true">{{ formatNumber(index + 1, ui.locale) }}</span>
                  <span class="t">
                    <span dir="auto">
                      {{ derivedFor(post).title || excerptFor(post) || mediaOnlyLabel(post) }}
                    </span>
                    <span class="m">{{ post.channel.title }} · {{ postDate(post) }}</span>
                  </span>
                </button>
              </li>
            </ol>
          </section>

          <section class="front-rail-block front-digest" aria-labelledby="front-rail-digest">
            <h2 id="front-rail-digest">{{ t("feed.digestTitle") }}</h2>
            <p class="summary">
              {{
                counts.unread > 0
                  ? t("feed.digestEta", { count: formatNumber(etaMinutes, ui.locale) })
                  : t("feed.digestAllRead")
              }}
            </p>
            <button
              type="button"
              class="front-btn front-btn-solid"
              :disabled="counts.unread === 0"
              @click="emit('start-review')"
            >
              {{ t("common.startReview") }}
            </button>
            <button
              type="button"
              class="front-text-link"
              :disabled="counts.unread === 0"
              @click="emit('mark-all')"
            >
              {{ t("common.markAllRead") }}
            </button>
            <ShortcutHints compact class="keys" />
          </section>

          <button type="button" class="front-btn front-btn-line" @click="emit('appearance')">
            <Icon name="settings" :size="16" />
            {{ t("common.appearance") }}
          </button>
        </aside>
      </main>

      <footer class="front-colophon">
        <span>{{ t("feed.frontFooter") }}</span>
        <span>
          {{ t("feed.frontFooterCount", {
            shown: formatNumber(posts.length, ui.locale),
            total: formatNumber(counts.total, ui.locale),
            date: formatJalaliDate(new Date(), ui.locale, { year: "numeric", month: "long", day: "numeric" }),
          }) }}
        </span>
      </footer>
    </div>

    <nav class="front-bottombar" :aria-label="t('nav.mobile')">
      <button
        type="button"
        :class="{ 'is-active': topic === 'all' }"
        @click="emit('reset')"
      >
        <Icon name="feed" :size="21" />
        <span>{{ t("style.b") }}</span>
      </button>
      <button type="button" @click="channelsOpen = true">
        <Icon name="channels" :size="21" />
        <span>{{ t("nav.channels") }}</span>
      </button>
      <button
        type="button"
        :class="{ 'is-active': topic === 'bm' }"
        @click="emit('view', 'bookmarked')"
      >
        <Icon name="bookmark" :size="21" />
        <span>{{ t("nav.bookmarks") }}</span>
      </button>
      <button type="button" @click="moreOpen = true">
        <Icon name="more" :size="21" />
        <span>{{ t("nav.more") }}</span>
      </button>
    </nav>

    <dialog
      ref="readerDialog"
      class="front-sheet"
      tabindex="-1"
      :aria-label="t('sample.readerLabel')"
      @close="onSheetClose"
      @cancel="onSheetCancel"
      @click="onSheetClick"
    >
      <div class="front-sheet-top">
        <button class="front-sheet-close" type="button" @click="closeSheet">
          <Icon :name="ui.dir === 'rtl' ? 'chevronRight' : 'chevronLeft'" :size="18" />
          <span>{{ t("feed.backToFront") }}</span>
        </button>
        <span class="front-sheet-brand" aria-hidden="true">{{ t("common.appName") }}</span>
        <div v-if="selectedPost" class="front-sheet-actions">
          <button
            class="front-sheet-act"
            type="button"
            :aria-pressed="selectedPost.is_bookmarked"
            :aria-label="selectedPost.is_bookmarked ? t('common.unbookmark') : t('common.bookmark')"
            :title="selectedPost.is_bookmarked ? t('common.unbookmark') : t('common.bookmark')"
            @click="emit('bookmark', selectedPost)"
          >
            <Icon name="bookmark" :size="17" />
            <span class="label">
              {{ selectedPost.is_bookmarked ? t("common.markedBookmark") : t("common.bookmark") }}
            </span>
          </button>
          <button
            class="front-sheet-act"
            type="button"
            :aria-pressed="selectedPost.is_read"
            :aria-label="selectedPost.is_read ? t('common.markUnread') : t('common.markRead')"
            :title="selectedPost.is_read ? t('common.markUnread') : t('common.markRead')"
            @click="emit('read', selectedPost, !selectedPost.is_read)"
          >
            <Icon name="check" :size="17" />
            <span class="label">
              {{ selectedPost.is_read ? t("post.read") : t("common.markRead") }}
            </span>
          </button>
          <a
            v-if="selectedPost.tg_link"
            class="front-sheet-act front-sheet-tg"
            :href="selectedPost.tg_link"
            target="_blank"
            rel="noopener noreferrer"
            :aria-label="t('common.openInTelegram')"
            :title="t('common.openInTelegram')"
          >
            <Icon name="external" :size="16" />
            <span class="label">{{ t("feed.inTelegram") }}</span>
          </a>
        </div>
      </div>
      <div class="front-sheet-scroll">
        <FeedArticle v-if="selectedPost" :post="selectedPost" variant="sheet" />
      </div>
    </dialog>

    <BaseDialog
      v-model:open="channelsOpen"
      :title="t('sample.channels')"
      :description="t('feed.channels')"
      size="sm"
    >
      <div class="front-picker">
        <button
          type="button"
          class="front-rail-channel"
          :class="{ 'is-active': channelId == null }"
          @click="chooseChannel(null)"
        >
          <span class="name">{{ t("feed.allChannels") }}</span>
        </button>
        <button
          v-for="channel in channels"
          :key="channel.id"
          type="button"
          class="front-rail-channel"
          :class="{ 'is-active': channelId === channel.id }"
          @click="chooseChannel(channel.id)"
        >
          <img
            v-if="safeAvatarUrl(channel.avatar_url)"
            :src="safeAvatarUrl(channel.avatar_url)"
            alt=""
            width="28"
            height="28"
            loading="lazy"
          />
          <span v-else class="front-avatar-dot" aria-hidden="true">
            {{ initialFor(channel.title) }}
          </span>
          <span class="name" dir="auto">{{ channel.title }}</span>
          <span class="num" :class="{ fresh: channelCount(channel.id) > 0 }">
            {{ formatNumber(channelCount(channel.id), ui.locale) }}
          </span>
        </button>
      </div>
    </BaseDialog>

    <FeedMoreDialog
      v-model:open="moreOpen"
      :can-review="counts.unread > 0"
      @start-review="emit('start-review')"
      @mark-all-read="emit('mark-all')"
      @appearance="emit('appearance')"
    />
  </div>
</template>
